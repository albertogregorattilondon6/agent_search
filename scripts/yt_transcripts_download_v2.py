from pathlib import Path
from youtube_transcript_api import YouTubeTranscriptApi

# Configuration
video_id = "bxd8Zui3v5Y"
vault_path = Path(r"C:\Dev\al_vault_obs\temp")

# Retrieve transcript
api = YouTubeTranscriptApi()
transcript = api.fetch(video_id)

# Create Markdown content
content = f"""---
source: https://www.youtube.com/watch?v={video_id}
type: youtube
---

# YouTube Transcript

"""

for snippet in transcript:
    content += snippet.text

# Save Markdown file
vault_path.mkdir(parents=True, exist_ok=True)
output_file = vault_path / f"{video_id}.md"
output_file.write_text(content, encoding="utf-8")

print(f"Transcript saved to: {output_file}")