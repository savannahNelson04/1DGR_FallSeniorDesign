# 1DGR_FallSeniorDesign

## What it is 
A matching tool for 1DGR. It reads candidate and company profiles and puts the best matches at the top of a list. It answers three questions:

Which jobs fit this candidate?
Which companies fit this candidate?
Which candidates fit this company?

Every match gets a score from 0 to 100 behind the scenes. The score only sorts the list and is never shown.

Built for CS 5351 Senior Design (SMU, Fall 2026) by Savannah Nelson and Inesh Vankayala. Sponsor: 1DGR.


## How it works
The diagrams are listed below. All percentages are defaults and can be changed on the Admin page.

1. Must pass. A candidate is only matched if they are open to work, authorized to work in the US, gave FCRA consent, and are actively looking. Jobs must be open and not paused.
2. Score. Each candidate and job pair is scored in four categories, then blended with weights.
3. Rank.
Candidate to Job: best score first.
Candidate to Company: for each company, find the candidate's best open job there (using the scores above). Then blend that job's four category scores. Companies are ranked by that result. Ties go to the newest company, and companies with no matching job go last.
Company to Candidates: most complete profile first. Ties go to the newest candidate.

An admin can change the weights on the Admin tab. Each set must total 100%, and every change is saved in a history.


<img width="600" alt="Screenshot 2026-11-12 at 12 13 01 AM" src="https://github.com/user-attachments/assets/dbbf2fd7-b758-47df-8551-05c2fa9e39a6" />

<img width="600" alt="Screenshot 2026-11-12 at 12 13 26 AM" src="https://github.com/user-attachments/assets/288708dd-2c2f-451a-8ef3-9d6e5b71fe80" />

<img width="600" alt="Screenshot 2026-11-12 at 12 13 40 AM" src="https://github.com/user-attachments/assets/5cd64ff2-e123-49e0-bc6d-e6302a414ebc" />

## How to run

Needs Python 3.9 or newer with tkinter. No other packages.

1. Download the project. On this GitHub page, click the green Code button, then Download ZIP. Do not download single files, because the app needs the whole folder. Unzip it (double-click the ZIP on a Mac).

2. Open Terminal, type cd  (with a space), drag the unzipped folder into the window, and press Enter.

3. Start the app.

Type in terminal : python3 ui_main.py


## To change sample data 

The algorithm currently loads the CSV files in matching-algorithm/data/sample/csv/: 100 students, 100 companies and 192 job postings (sample data, not real 1DGR data). It reads student_profiles.csv, job_postings.csv, company_profiles.csv, student_higher_education.csv, users.csv and expected_matches.csv.

To use different data, there is no page for it. Open ui_matching.py and change:

python
DATA_DIR = ALGO_DIR / "data" / "sample"     folder of CSV files to load
AS_OF = date(2026, 10, 22)                  set to None when using real data

The folder needs at least student_profiles.csv and job_postings.csv. Use matching-algorithm/data/sample, not the top-level sample/ folder, which is missing fields the must-pass check needs.


## Main files 

ui_main.py: user interface creation page
ui_matching.py: connects the app to the matching code, and sets the data folder
company_matching.py: Candidate to Company ranking
admin_settings.py: saves weights and the change history
matching-algorithm/matching/: the scoring engine and data loader
