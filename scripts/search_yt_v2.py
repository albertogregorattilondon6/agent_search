import urllib.parse
import yt_dlp

# channel_handle = "@francescociulla"
# query = "docker tutorial"
channel_handle = "@drekberg"
query = "vitamin d"
encoded_query = urllib.parse.quote(query)

channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"

ydl_opts = {
    "extract_flat": True,
    "quiet": True,
    "playlistend": 5,  # Limit to top 5 results
}
with yt_dlp.YoutubeDL(ydl_opts) as ydl:
  info = ydl.extract_info(channel_url, download=False)
  for entry in info.get("entries", []):
    if not entry:
      continue

    print(
        f" {entry.get('title')} -"
        f" {entry.get('release_year')} -"
        f" {entry.get('url')}"
    )
