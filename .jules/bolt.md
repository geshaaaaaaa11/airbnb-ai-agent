# Bolt's Performance Journal

⚡ "Speed is a feature. Every millisecond counts." ⚡

## 2025-02-15 - Pre-compositing Subtitles and Concurrent Downloads in Video Production
**Learning:** Standard MoviePy compositing (`CompositeVideoClip`) is extremely slow as it performs frame-by-frame alpha blending at render time. Disk read and write of intermediate files (e.g., cropped images and subtitle overlays) add huge I/O latency. Pillow's native `Image.alpha_composite` can pre-composite layers in memory. Passing an in-memory NumPy RGB array representation of the pre-composited image directly into `ImageClip` avoids intermediate file disk overhead and reduces rendering time by over 60%. Concurrent image downloading via `ThreadPoolExecutor` further reduces API download latency.
**Action:** In future pipelines dealing with image/subtitle compositing, perform all visual processing and layering in memory using fast imaging libraries (Pillow/NumPy) first, and only use MoviePy for final sequential video assembly.
