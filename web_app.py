#!/usr/bin/env python3
import os
import json
import asyncio
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, BackgroundTasks, Form
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from core.pipeline import VideoClippingPipeline

app = FastAPI(title="AI Video Clipper Dashboard")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUT_DIR = Path("output_clips").resolve()
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static_clips", StaticFiles(directory=str(OUTPUT_DIR)), name="static_clips")

# Global job status store
job_status = {
    "state": "idle",       # idle | running | completed | error
    "message": "Ready to clip videos",
    "progress": 0,
    "result": None,
    "error": None
}

def run_clipping_task(source: str, num_clips: int, mode: str, quality: str, burn_captions: bool, min_len: float, max_len: float):
    global job_status
    try:
        job_status["state"] = "running"
        job_status["progress"] = 5
        job_status["message"] = "Initializing pipeline..."
        job_status["error"] = None
        job_status["result"] = None

        pipeline = VideoClippingPipeline(
            output_dir=str(OUTPUT_DIR),
            whisper_model="base",
            min_duration=min_len,
            max_duration=max_len,
            reframing_mode=mode,
            quality=quality,
            burn_captions=burn_captions
        )

        def progress_cb(msg: str, pct: float):
            job_status["message"] = msg
            job_status["progress"] = pct

        res = pipeline.process(source, num_clips=num_clips, progress_callback=progress_cb)

        # Adapt file paths for browser access
        for clip in res.get("clips", []):
            rel_path = os.path.relpath(clip["file_path"], str(OUTPUT_DIR))
            clip["web_url"] = f"/static_clips/{rel_path}"

        job_status["state"] = "completed"
        job_status["progress"] = 100
        job_status["message"] = "All clips generated successfully!"
        job_status["result"] = res
    except Exception as e:
        job_status["state"] = "error"
        job_status["message"] = f"Error: {str(e)}"
        job_status["error"] = str(e)

@app.get("/api/status")
def get_status():
    return JSONResponse(job_status)

@app.post("/api/clip")
def start_clipping(
    background_tasks: BackgroundTasks,
    source: str = Form(...),
    num_clips: int = Form(3),
    mode: str = Form("cinema_canvas"),
    quality: str = Form("1080p_premium"),
    burn_captions: bool = Form(True),
    min_len: float = Form(15.0),
    max_len: float = Form(60.0)
):
    global job_status
    if job_status["state"] == "running":
        return JSONResponse({"status": "busy", "message": "A job is already running"}, status_code=400)

    background_tasks.add_task(
        run_clipping_task,
        source=source,
        num_clips=num_clips,
        mode=mode,
        quality=quality,
        burn_captions=burn_captions,
        min_len=min_len,
        max_len=max_len
    )
    return JSONResponse({"status": "started", "message": "Clipping started in background"})

@app.get("/", response_class=HTMLResponse)
def index():
    html_content = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI Video Clipper Dashboard</title>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, sans-serif;
      background: #0f172a;
      color: #f8fafc;
      min-height: 100vh;
      padding: 30px 20px;
    }
    .container { max-width: 1100px; margin: 0 auto; }
    header { text-align: center; margin-bottom: 40px; }
    header h1 {
      font-size: 2.5rem;
      font-weight: 800;
      background: linear-gradient(135deg, #38bdf8 0%, #818cf8 50%, #c084fc 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      margin-bottom: 8px;
    }
    header p { color: #94a3b8; font-size: 1.1rem; }
    
    .card {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 16px;
      padding: 28px;
      margin-bottom: 24px;
      box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
    }
    
    .form-group { margin-bottom: 20px; }
    label { display: block; font-weight: 600; margin-bottom: 8px; color: #cbd5e1; font-size: 0.95rem; }
    input[type="text"], select {
      width: 100%;
      padding: 14px 16px;
      background: #0f172a;
      border: 1px solid #475569;
      border-radius: 10px;
      color: #f8fafc;
      font-size: 1rem;
      outline: none;
      transition: border-color 0.2s;
    }
    input[type="text"]:focus, select:focus { border-color: #38bdf8; }
    
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
    .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 20px; }
    
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 100%;
      padding: 16px;
      background: linear-gradient(135deg, #2563eb, #7c3aed);
      color: white;
      font-weight: 700;
      font-size: 1.1rem;
      border: none;
      border-radius: 10px;
      cursor: pointer;
      transition: opacity 0.2s, transform 0.1s;
    }
    .btn:hover { opacity: 0.92; transform: translateY(-1px); }
    .btn:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
    
    .progress-box {
      margin-top: 24px;
      background: #0f172a;
      border: 1px solid #334155;
      border-radius: 12px;
      padding: 20px;
      display: none;
    }
    .progress-bar-bg {
      background: #1e293b;
      height: 12px;
      border-radius: 6px;
      overflow: hidden;
      margin: 12px 0;
    }
    .progress-bar-fill {
      background: linear-gradient(90deg, #38bdf8, #818cf8);
      height: 100%;
      width: 0%;
      transition: width 0.3s;
    }
    .progress-text { font-size: 0.95rem; color: #94a3b8; display: flex; justify-content: space-between; }
    
    .clips-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      gap: 24px;
      margin-top: 20px;
    }
    .clip-card {
      background: #0f172a;
      border: 1px solid #334155;
      border-radius: 12px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .clip-card video {
      width: 100%;
      aspect-ratio: 9/16;
      background: black;
      object-fit: cover;
    }
    .clip-details { padding: 16px; flex-grow: 1; display: flex; flex-direction: column; }
    .clip-title { font-weight: 700; font-size: 1rem; margin-bottom: 6px; line-height: 1.3; }
    .clip-meta { font-size: 0.85rem; color: #94a3b8; margin-bottom: 12px; }
    .clip-download {
      margin-top: auto;
      display: block;
      text-align: center;
      padding: 10px;
      background: #334155;
      color: #38bdf8;
      text-decoration: none;
      font-weight: 600;
      border-radius: 6px;
      transition: background 0.2s;
    }
    .clip-download:hover { background: #475569; }
    
    .checkbox-label {
      display: flex;
      align-items: center;
      gap: 10px;
      cursor: pointer;
      user-select: none;
      margin-top: 28px;
    }
    .checkbox-label input { width: 18px; height: 18px; accent-color: #38bdf8; }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>🎬 AI Video Clipper</h1>
      <p>Transform YouTube & Twitch videos into viral 9:16 vertical shorts automatically</p>
    </header>

    <div class="card">
      <form id="clipForm">
        <div class="form-group">
          <label for="source">Video URL or Local File Path</label>
          <input type="text" id="source" name="source" placeholder="https://www.youtube.com/watch?v=... or /path/to/video.mp4" required>
        </div>

        <div class="grid-2">
          <div class="form-group">
            <label for="num_clips">Number of Clips</label>
            <select id="num_clips" name="num_clips">
              <option value="1">1 Clip</option>
              <option value="2">2 Clips</option>
              <option value="3" selected>3 Clips</option>
              <option value="5">5 Clips</option>
            </select>
          </div>

          <div class="form-group">
            <label for="quality">Video Quality</label>
            <select id="quality" name="quality">
              <option value="1080p_premium" selected>1080p Premium HD (Enhanced Bitrate)</option>
              <option value="1080p">1080p HD</option>
              <option value="720p">720p HD</option>
              <option value="480p">480p</option>
              <option value="360p">360p</option>
              <option value="auto">Auto (Best Available)</option>
            </select>
          </div>
        </div>

        <div class="grid-2">
          <div class="form-group">
            <label for="mode">Reframing Style</label>
            <select id="mode" name="mode">
              <option value="cinema_canvas" selected>Cinema Canvas (High Quality 65% Fill + Ambient Blur)</option>
              <option value="smart_crop">Full-Bleed Smart Crop (9:16 Face Centering)</option>
              <option value="split_screen">Split Screen (Top: Speaker Zoomed / Bottom: Full Scene)</option>
              <option value="blur_canvas">Classic Blur Canvas (16:9 Centered)</option>
              <option value="center_crop">Center Crop (9:16)</option>
            </select>
          </div>

          <div class="form-group">
            <label class="checkbox-label">
              <input type="checkbox" id="burn_captions" name="burn_captions" checked>
              <span>Burn Styled Captions</span>
            </label>
          </div>
        </div>

        <div class="grid-2">
          <div class="form-group">
            <label for="min_len">Min Duration (seconds)</label>
            <input type="text" id="min_len" name="min_len" value="15">
          </div>
          <div class="form-group">
            <label for="max_len">Max Duration (seconds)</label>
            <input type="text" id="max_len" name="max_len" value="60">
          </div>
        </div>

        <button type="submit" id="submitBtn" class="btn">🚀 Generate Vertical Clips</button>
      </form>

      <div id="progressBox" class="progress-box">
        <div class="progress-text">
          <span id="statusMsg">Processing video...</span>
          <span id="statusPct">0%</span>
        </div>
        <div class="progress-bar-bg">
          <div id="progressFill" class="progress-bar-fill"></div>
        </div>
      </div>
    </div>

    <div id="resultsCard" class="card" style="display: none;">
      <h2 style="font-size: 1.4rem; margin-bottom: 8px;">✨ Generated Vertical Clips</h2>
      <p id="resultsSub" style="color: #94a3b8; font-size: 0.95rem; margin-bottom: 20px;"></p>
      <div id="clipsGrid" class="clips-grid"></div>
    </div>
  </div>

  <script>
    const form = document.getElementById('clipForm');
    const submitBtn = document.getElementById('submitBtn');
    const progressBox = document.getElementById('progressBox');
    const statusMsg = document.getElementById('statusMsg');
    const statusPct = document.getElementById('statusPct');
    const progressFill = document.getElementById('progressFill');
    const resultsCard = document.getElementById('resultsCard');
    const clipsGrid = document.getElementById('clipsGrid');
    const resultsSub = document.getElementById('resultsSub');

    let pollInterval = null;

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      submitBtn.disabled = true;
      progressBox.style.display = 'block';
      resultsCard.style.display = 'none';

      const formData = new FormData(form);
      formData.set('burn_captions', document.getElementById('burn_captions').checked);

      try {
        const res = await fetch('/api/clip', { method: 'POST', body: formData });
        const data = await res.json();
        if (res.ok) {
          startPolling();
        } else {
          alert('Error: ' + data.message);
          submitBtn.disabled = false;
        }
      } catch (err) {
        alert('Network error: ' + err);
        submitBtn.disabled = false;
      }
    });

    function startPolling() {
      if (pollInterval) clearInterval(pollInterval);
      pollInterval = setInterval(async () => {
        try {
          const res = await fetch('/api/status');
          const data = await res.json();
          
          statusMsg.textContent = data.message;
          statusPct.textContent = data.progress + '%';
          progressFill.style.width = data.progress + '%';

          if (data.state === 'completed') {
            clearInterval(pollInterval);
            submitBtn.disabled = false;
            displayResults(data.result);
          } else if (data.state === 'error') {
            clearInterval(pollInterval);
            submitBtn.disabled = false;
            alert('Failed: ' + data.error);
          }
        } catch (err) {
          console.error(err);
        }
      }, 1000);
    }

    function displayResults(result) {
      if (!result || !result.clips) return;
      resultsCard.style.display = 'block';
      resultsSub.textContent = `Saved to: ${result.output_directory}`;
      clipsGrid.innerHTML = '';

      result.clips.forEach(clip => {
        const card = document.createElement('div');
        card.className = 'clip-card';
        card.innerHTML = `
          <video controls preload="metadata">
            <source src="${clip.web_url}" type="video/mp4">
          </video>
          <div class="clip-details">
            <div class="clip-title">${clip.title}</div>
            <div class="clip-meta">Duration: ${clip.duration}s | Score: ${clip.score}</div>
            <a href="${clip.web_url}" download="${clip.file_name}" class="clip-download">⬇ Download Clip</a>
          </div>
        `;
        clipsGrid.appendChild(card);
      });
    }
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Starting Video Clipper Dashboard at http://localhost:{port}")
    uvicorn.run("web_app:app", host="0.0.0.0", port=port, reload=False)
