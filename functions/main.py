import os
import time
from multiprocessing import Pool, cpu_count
from firebase_functions import https_fn, storage_fn
from firebase_admin import initialize_app, storage, firestore
from moviepy.editor import VideoFileClip, concatenate_videoclips, vfx
import tempfile

initialize_app()

def process_segment(args):
    """
    Function to process a single segment of the video.
    args: (segment_id, input_path, start_time, end_time, effect)
    """
    segment_id, input_path, start_time, end_time, effect, output_dir = args
    try:
        start_ts = time.time()
        clip = VideoFileClip(input_path).subclip(start_time, end_time)
        
        if effect == 'grayscale':
            processed = clip.fx(vfx.blackwhite)
        elif effect == 'mirror':
            processed = clip.fx(vfx.mirror_x)
        else:
            processed = clip
            
        output_path = os.path.join(output_dir, f"segment_{segment_id}.mp4")
        processed.write_videofile(output_path, codec="libx264", audio_codec="aac", logger=None)
        
        duration = time.time() - start_ts
        return {"segment_id": segment_id, "duration": duration, "path": output_path}
    except Exception as e:
        return {"segment_id": segment_id, "error": str(e)}

@https_fn.on_request(timeout_sec=300, memory=2048)
def process_video_parallel(req: https_fn.Request) -> https_fn.Response:
    # Set CORS headers for the preflight request
    if req.method == 'OPTIONS':
        # Allows GET requests from any origin with the Content-Type
        # header and caches preflight response for an 3600s
        headers = {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'POST',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Max-Age': '3600'
        }
        return https_fn.Response(status=204, headers=headers)

    # Set CORS headers for the main request
    headers = {
        'Access-Control-Allow-Origin': '*'
    }
        
    data = req.get_json()
    file_path = data.get('file_path') # Storage path
    effect = data.get('effect', 'grayscale')
    job_id = data.get('job_id')
    
    print(f"Starting job {job_id} with effect {effect}. CPU Count: {cpu_count()}")
    
    if not file_path or not job_id:
        return https_fn.Response("Missing parameters", status=400, headers=headers)

    db = firestore.client()
    job_ref = db.collection('jobs').document(job_id)
    
    bucket = storage.bucket()
    blob = bucket.blob(file_path)
    
    with tempfile.TemporaryDirectory() as tmp_dir:
        input_file = os.path.join(tmp_dir, "input_video.mp4")
        blob.download_to_filename(input_file)
        
        clip = VideoFileClip(input_file)
        total_duration = clip.duration
        segment_duration = 10
        num_segments = int(total_duration // segment_duration)
        if total_duration % segment_duration > 0:
            num_segments += 1
            
        job_ref.update({
            "status": "processing",
            "segments_total": num_segments,
            "segments_completed": 0
        })

        # Prepare arguments for multiprocessing
        tasks = []
        for i in range(num_segments):
            start = i * segment_duration
            end = min((i + 1) * segment_duration, total_duration)
            tasks.append((i, input_file, start, end, effect, tmp_dir))

        # Parallel Processing
        start_parallel = time.time()
        pool = Pool(processes=cpu_count())
        results = pool.map(process_segment, tasks)
        pool.close()
        pool.join()
        parallel_time = time.time() - start_parallel
        
        # Sequential estimate (sum of durations)
        sequential_time = sum([r.get('duration', 0) for r in results])
        
        # Re-merge
        processed_clips_paths = [r['path'] for r in results if 'path' in r]
        final_clips = [VideoFileClip(p) for p in processed_clips_paths]
        final_video = concatenate_videoclips(final_clips)
        
        final_output = os.path.join(tmp_dir, "final_output.mp4")
        final_video.write_videofile(final_output, codec="libx264", audio_codec="aac", logger=None)
        
        # Upload result
        result_blob_path = f"results/{job_id}/final.mp4"
        result_blob = bucket.blob(result_blob_path)
        result_blob.upload_from_filename(final_output)
        result_blob.make_public()
        
        job_ref.update({
            "status": "completed",
            "parallel_time": parallel_time,
            "sequential_time": sequential_time,
            "result_url": result_blob.public_url,
            "segments_completed": num_segments
        })

        return https_fn.Response("Success", status=200, headers=headers)

