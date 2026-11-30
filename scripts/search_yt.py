# !pip
# install - q
# yt - dlp

import yt_dlp
import pandas as pd
from datetime import datetime

# Configuration
channel_url = 'https://www.youtube.com/@francescociulla'
search_keyword = 'docker tutorial'
since_date = '20220101'  # format: YYYYMMDD

# yt-dlp options to search and match
ydl_opts = {
    'quiet': True,
    'extract_flat': True,  # Fast extraction (only metadata, doesn't download videos)
    'playlistreverse': True,
    'match_filter': f"title ~= '(?i){search_keyword}'",  # Case-insensitive title match
}

records = []

print(f"Searching videos on {channel_url} matching '{search_keyword}'...")
with yt_dlp.YoutubeDL(ydl_opts) as ydl:
    try:
        # Fetch channel video list
        result = ydl.extract_info(f"{channel_url}/videos", download=False)

        if 'entries' in result:
            for entry in result['entries']:
                if not entry:
                    continue

                # Extract date from upload date metadata
                upload_date = entry.get('upload_date')  # Format: YYYYMMDD

                # Apply the date filter (since 2022-01-01)
                if upload_date and upload_date >= since_date:
                    # Format date for readability
                    formatted_date = datetime.strptime(upload_date, "%Y%m%d").strftime("%Y-%m-%d")

                    records.append({
                        'url': f"https://www.youtube.com/watch?v={entry.get('id')}",
                        'video_title': entry.get('title'),
                        'publication_date': formatted_date
                    })

    except Exception as e:
        print(f"An error occurred: {e}")

# Display the structured results in a DataFrame
df_results = pd.DataFrame(records)
if not df_results.empty:
    print(f"Successfully found {len(df_results)} videos!")
    display(df_results)
else:
    print("No matching videos found with the specified keyword and date range on this channel.")

# test