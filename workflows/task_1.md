## Description
Goal of this task is to go through the list of youTube channels and web sites available at rources/info_sources.md and search relevant videos, pages and documents related to the topic provided in resources/topic.md

Relevant videos and web pages will be inserted into  an Excel file with the following fields (columns):
- youTube channel or Web Site url
- video or page/document url
- note about why the video/page has been selected
- my_selection: empty column
- processed: empty column

## Input
resources/topic.md
rources/info_sources.md

## Logic
Search video titles and descriptions, search web pages using the keywords provided in the topic.md file. 
Filter using the publication Year FROM provided for each info source in the info_source.md file
Create an entry into the search_results.xlsx file following the structure provided in the project_specs.md file


## Output   
scripts/    save the python file(s) in this folder
output/search_results.xslx
