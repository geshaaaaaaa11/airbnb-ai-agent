# Bolt's Performance Optimization Journal

## 2025-05-18 - Vertical Video Generation Optimizations in MoviePy
**Learning:** In MoviePy-based vertical video rendering pipelines, generating multi-layered composition clips (like `CompositeVideoClip` containing background images and subtitle overlay clips) is incredibly CPU-bound and slow. MoviePy performs frame-by-frame alpha blending in pure Python/NumPy on high-resolution (1080x1920) image layers, leading to severe CPU bottlenecks (taking ~181 seconds for a single 15-second promo video). Additionally, loading fonts and writing/reading intermediate high-resolution PNG layers to/from the file system creates disk I/O bottlenecks.

By pre-compositing the subtitle overlays directly onto background images in-memory using Pillow's C-accelerated `Image.alpha_composite` and passing the resulting image as an in-memory NumPy RGB array to `ImageClip`, we completely bypass disk writes/reads for processed frames and eliminate MoviePy's slow frame-by-frame blending loop.
Furthermore, downloading listing images concurrently with `ThreadPoolExecutor` and deduplicating URLs reduces HTTP wait latencies.

**Action:** Avoid using multi-layered `CompositeVideoClip` in MoviePy for static/text overlays whenever possible. Instead, pre-composite visual overlays, subtitles, and watermarks directly onto base images in-memory using Pillow (PIL), and load the single pre-composited image directly into `ImageClip` via NumPy arrays. Cache font loaders and download resources in parallel.
