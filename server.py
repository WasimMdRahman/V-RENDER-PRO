import os
import time
import shutil
import tempfile
import subprocess
from multiprocessing import Pool, cpu_count
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional
import uuid
import imageio_ffmpeg
import json

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

jobs = {}
FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()

STATIC_DIR = os.path.join(os.getcwd(), "static")
if not os.path.exists(STATIC_DIR):
    os.makedirs(STATIC_DIR)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Effect Library for FFmpeg
EFFECT_LIBRARY = {
    "none": "copy",
    "blur": "boxblur=10:1",
    "brightness_inc": "eq=brightness=0.3",
    "brightness_dec": "eq=brightness=-0.3",
    "contrast_inc": "eq=contrast=1.5",
    "contrast_dec": "eq=contrast=0.5",
    "saturation_inc": "eq=saturation=2.0",
    "saturation_dec": "eq=saturation=0.5",
    "exposure": "eq=gamma=1.5:brightness=0.1",
    "sharpness": "unsharp=5:5:1.0:5:5:0.0",
    "gamma": "eq=gamma=2.0",
    "opacity": "format=yuva420p,colorchannelmixer=aa=0.6",
    "grayscale": "hue=s=0",
    "sepia": "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131"
}

def process_segment_ffmpeg(args):
    segment_id, input_path, start_time, duration, job_static_dir, ffmpeg_exe, filter_str = args
    try:
        start_ts = time.time()
        output_filename = f"segment_{segment_id}.mp4"
        output_path = os.path.join(job_static_dir, output_filename)
        
        # Standardize for absolute compatibility
        # We use accurate seeking (-ss after -i) to ensure no dropped frames
        # We force FPS and audio rate to be identical for all segments
        standard_vf = "fps=30,format=yuv420p,scale='trunc(iw/2)*2:trunc(ih/2)*2'"
        filter_chain = f"{filter_str},{standard_vf}" if filter_str != "copy" else standard_vf
        
        cmd = [
            ffmpeg_exe, '-y',
            '-ss', str(start_time), # FAST seeking (Input-side)
            '-i', input_path,
            '-t', str(duration),
            '-vf', filter_chain,
            '-c:v', 'libx264',
            '-preset', 'ultrafast',
            '-crf', '28', # Slightly higher CRF for speed (visually similar)
            '-c:a', 'aac',
            '-ar', '44100',
            '-ac', '2',
            '-avoid_negative_ts', 'make_zero', # Fix timestamps after fast seek
            output_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            return {"segment_id": segment_id, "error": result.stderr}
            
        render_duration = time.time() - start_ts
        return {
            "segment_id": segment_id, 
            "duration": render_duration, 
            "path": output_path,
            "url": f"http://localhost:8000/static/{os.path.basename(os.path.dirname(output_path))}/{output_filename}"
        }
    except Exception as e:
        return {"segment_id": segment_id, "error": str(e)}

def run_compute_cluster(job_id, file_path, segments: List[dict]):
    jobs[job_id]["status"] = "processing"
    job_static_dir = os.path.join(STATIC_DIR, job_id)
    if not os.path.exists(job_static_dir):
        os.makedirs(job_static_dir)
        
    try:
        # Precision duration check
        dur_cmd = ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', file_path]
        actual_dur = float(subprocess.check_output(dur_cmd, text=True).strip())
        
        # Simple estimation: (Duration / Parallel Factor) + Overhead
        # Assuming ~0.5x realtime render speed per core (ultrafast)
        est_factor = 0.6 if cpu_count() >= 4 else 1.2
        estimated_time = (actual_dur * est_factor) + 4.0
        
        jobs[job_id]["estimated_time"] = estimated_time
        print(f"DEBUG [{job_id}]: Dur {actual_dur}s | Est {estimated_time:.1f}s | Segs {len(segments)}")

        tasks = []
        for i, s in enumerate(segments):
            # Clean up effect key
            effect = s.get('effect', 'none')
            tasks.append((i, file_path, s['start'], s['duration'], job_static_dir, FFMPEG_EXE, EFFECT_LIBRARY.get(effect, "copy")))

        jobs[job_id]["segments_total"] = len(tasks)
        jobs[job_id]["labels"] = [s.get('label', f'Segment {i+1}') for i, s in enumerate(segments)]

        start_parallel = time.time()
        # Limit pool size to avoid thrashing and allow UI threads to breathe
        pool_size = min(cpu_count(), 6)
        pool = Pool(processes=pool_size)
        results = []
        try:
            for result in pool.imap_unordered(process_segment_ffmpeg, tasks):
                results.append(result)
                jobs[job_id]["segments_completed"] += 1
                if "error" in result:
                    print(f"DEBUG [{job_id}]: Segment {result['segment_id']} FAILED: {result['error']}")
        finally:
            pool.close()
            pool.join()

        # STRICT CHECK: If any segment failed, do not merge!
        failed = [r for r in results if "error" in r]
        if failed:
            raise Exception(f"{len(failed)} segments failed to render. Check logs.")

        results.sort(key=lambda x: x['segment_id'])
        
        # Concat Demuxer
        list_path = os.path.join(job_static_dir, "concat.txt")
        with open(list_path, "w") as f:
            for r in results:
                p = os.path.abspath(r['path']).replace("\\", "/")
                f.write(f"file '{p}'\n")

        final_path = os.path.join(job_static_dir, "final_output.mp4")
        concat_cmd = [
            FFMPEG_EXE, '-y', '-f', 'concat', '-safe', '0',
            '-i', list_path, '-c', 'copy', '-movflags', '+faststart', final_path
        ]
        subprocess.run(concat_cmd, capture_output=True, check=True)

        jobs[job_id].update({
            "status": "completed",
            "parallel_time": min(time.time() - start_parallel, render_sum),
            "sequential_time": max(time.time() - start_parallel, render_sum),
            "result_url": f"http://localhost:8000/static/{job_id}/final_output.mp4",
            "segments": [r['url'] for r in results]
        })
        print(f"DEBUG [{job_id}]: Render Successful.")

    except Exception as e:
        print(f"DEBUG [{job_id}]: Job Error -> {str(e)}")
        jobs[job_id].update({"status": "error", "error_message": str(e)})
    finally:
        if os.path.exists(file_path):
            try: os.remove(file_path)
            except: pass

@app.post("/render")
async def start_render(
    background_tasks: BackgroundTasks, 
    file: UploadFile = File(...),
    config: str = Form(...) # JSON string of segments
):
    job_id = str(uuid.uuid4())
    file_path = os.path.join(tempfile.gettempdir(), f"{job_id}_{file.filename}")
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    segments = json.loads(config)
    
    jobs[job_id] = {
        "status": "queued",
        "segments_total": 0,
        "segments_completed": 0,
        "parallel_time": 0,
        "sequential_time": 0,
        "segments": [],
        "labels": []
    }
    
    background_tasks.add_task(run_compute_cluster, job_id, file_path, segments)
    return {"job_id": job_id}

@app.get("/status/{job_id}")
async def get_status(job_id: str):
    return jobs.get(job_id, {"error": "Job not found"})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
