# Project specifications

## 1. Overview
Aim of this project is to create an agent that searches for a specific topic in a list of Youtube channels, web sites and locally archived material (obsidian).
Its goal is to produce a list with the url of top relevant materials about the topic researched.

The following step is to manually select the material to be added to the local knowledge base (obsidian).

Last step is for the agent to download documents selected into the obsidian vault. (tasks for this step are not defined yet)

## 2. High-level plan
task_1: go through the list of youTube channels and web sites and search relevant videos, pages and documents related to the topic. Add most relevant entries (url) into an excel file

Once completed task_1, I will manually review the excel file and flag the resources that will be processed by task_2 (column my_selection = 'Y') 

task_2: the agent will try to downlaod the contant of the url into an obsidian vault. When successfully downloaded, fill the processed column of the excel file with 'Done' (NOT YET DEFINED)

## 3. Input
resources/topic.md this file contains the topic to be searched
resources/info_sources.md this file contains the list of youTube channels and web sites to focus the reasearch on, the publication year FROM, the number of relevant entries to be added into the excel file

## 4. Processing steps
read and execute task_1 only

## 5. Output
resources/search_results.xslx this excel file contains the research results