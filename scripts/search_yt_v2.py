import urllib.parse
import yt_dlp
from datetime import datetime, date

channel_handle = "@francescociulla"  
query = "docker tutorial"
encoded_query = urllib.parse.quote(query)
start_date = "20220101"  # YYYYMMDD (inclusive)
# end_date = date.today()  # YYYYMMDD (inclusive)
end_date = "20261115"

channel_url = f"https://www.youtube.com/{channel_handle}/search?query={encoded_query}"

ydl_opts = {
    "extract_flat": True,
    "quiet": True,
    "playlistend": 5,  # Limit to top 5 results
    "daterange": yt_dlp.utils.DateRange(start_date, end_date),
}

with yt_dlp.YoutubeDL(ydl_opts) as ydl:
  info = ydl.extract_info(channel_url, download=False)
  for entry in info.get("entries", []):
    if not entry:
      continue

    raw_date = entry.get("upload_date")  # Format: 'YYYYMMDD'
    formatted_date = (
        datetime.strptime(raw_date, "%Y%m%d").strftime("%Y-%m-%d")
        if raw_date
        else "Unknown"
    )

    print(
        f"[{entry.get("upload_date")}] {entry.get('title')} -"
        f" {entry.get('url')}"
    )
