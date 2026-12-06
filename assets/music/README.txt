Royalty-Free Music Fallback Library
===================================
Drop `.mp3` or `.wav` tracks here as a local fallback (or primary baked audio).
You can organize tracks by pillar inside subfolders:
- `assets/music/motivational/`
- `assets/music/emotional/`
- `assets/music/heartbreak/`

Or place general ambient tracks directly inside `assets/music/`.
If no audio files are present and Meta `/ig_audio` is unavailable (e.g., `--mock` mode),
the agent automatically synthesizes a clean 8.5-second warm ambient chord `.wav` track.
