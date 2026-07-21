# Bolt's Performance Journal

This journal records critical performance learnings and codebase-specific performance patterns/anti-patterns.

## 2025-02-18 - Eliminating Lossless Image File I/O in Video Pipelines
**Learning:** MoviePy's `ImageClip` accepts NumPy arrays representing images directly. In a vertical promo video generation pipeline, resizing and cropping a 1080x1920 image and generating subtitle overlay images, then saving them as lossless `.png` files to disk and reading them back for every clip segment is an enormous bottleneck (costing ~0.5s per segment due to PNG compression, disk writes, and disk reads). Passing the image directly as a NumPy array (`np.array(img)`) avoids disk I/O completely, giving a >11x speedup on this operation.
**Action:** Always construct `ImageClip` from in-memory NumPy arrays when processing images dynamically inside the application instead of using temporary files.

## 2025-02-18 - PIL Font Loading Caching
**Learning:** Loading truetype fonts with `ImageFont.truetype` for every dynamic subtitle overlay costs unnecessary file reads and parsing.
**Action:** Cache the parsed font objects in a class/instance dictionary indexed by the font size to reduce redundant font loading time by ~13x.
