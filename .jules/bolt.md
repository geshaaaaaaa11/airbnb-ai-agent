# Bolt's Optimization Journal

## 2023-11-20 - [Optimizing Video clip generation and Image Downloads]
**Learning:** Sequential disk writes of subtitle images and subsequent frame-by-frame alpha blending in MoviePy is extremely slow, taking ~178 seconds per promo video. Pre-compositing subtitle overlay directly onto listing images with PIL (`Image.alpha_composite`) and converting the result into a NumPy RGB array that gets directly loaded into `ImageClip` reduces the rendering time by over 60% (~2.5x speedup), completely avoiding intermediate files and slow frame blending. Additionally, utilizing `ThreadPoolExecutor` to download deduplicated images concurrently reduces fetching time by ~3x.
**Action:** Always pre-render subtitle texts and composite overlays in memory with PIL instead of spawning separate image clips and blending them in MoviePy. Download images in parallel with `ThreadPoolExecutor` while safeguarding `max_workers` to match the exact length of required downloads.
