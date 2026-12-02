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


<img width="1066" height="608" alt="Screenshot 2026-11-12 at 12 13 01 AM" src="https://github.com/user-attachments/assets/dbbf2fd7-b758-47df-8551-05c2fa9e39a6" />

<img width="1061" height="596" alt="Screenshot 2026-11-12 at 12 13 26 AM" src="https://github.com/user-attachments/assets/288708dd-2c2f-451a-8ef3-9d6e5b71fe80" />

<img width="1060" height="595" alt="Screenshot 2026-11-12 at 12 13 40 AM" src="https://github.com/user-attachments/assets/5cd64ff2-e123-49e0-bc6d-e6302a414ebc" />
