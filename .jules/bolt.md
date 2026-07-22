# Bolt's Journal - Critical Learnings Only

## 2025-02-17 - [Optimizing Video Generator and DB Query Performance]
**Learning:** Bypassing slow disk writes (e.g., temporary subtitle PNG files) and using in-memory PIL/NumPy arrays directly with MoviePy speeds up vertical video segment compilation. To support true subtitle transparency, explicit splitting of the RGBA array into an RGB image clip and a separate alpha mask clip (`is_mask=True`) is required. Additionally, SQLite table scans for sorting lists in descending order can be resolved by adding indexes on frequently sorted fields like `created_at` and `timestamp`.
**Action:** Use in-memory RGBA to RGB+Alpha mask conversion for transparent overlays in MoviePy, download images concurrently, and define DB indexes on query-sorting fields.
