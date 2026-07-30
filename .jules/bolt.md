# Bolt's Performance Journal

This is a journal of critical learning experiences and performance optimizations for this repository.

## 2025-02-18 - [In-memory pre-compositing of subtitle overlays]
**Learning:** Writing intermediate processed images and subtitle overlay frames as PNG files to disk before feeding them into MoviePy's ImageClip class incurs significant disk I/O latency. Additionally, using MoviePy's CompositeVideoClip for frame-by-frame alpha blending of static subtitles over static images is highly inefficient and CPU-heavy.
**Action:** Pre-composite subtitle overlays directly onto resized listing images in-memory using Pillow (`Image.alpha_composite`), load the final RGB Pillow image directly into ImageClip using an in-memory NumPy RGB array, and cache font loading to avoid repeated filesystem lookups.
