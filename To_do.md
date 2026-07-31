### Setup
**Step:1** Create a virtual enviornment  
`python -m venv .venv`  

**Step:2** Activate it  
`.venv\Scripts\activate.bat` ---- for command prompt  
`.venv\Scripts\Activate.ps1` ---- for powershell 

**Step:3** Download dependencies  
`pip install pygame` 


### Future Plans:
For the engine itself:
    1.  Switch to numpy arrays
    2.  Switch to bitboards
    3.  Rewrite the engine in C++

For the board/UI:
    1.  Rewrite in html/css/js

For the bot:
    1. Implement Piece-Square-Boards
    2. Implement Game-Phases
    3. Implement Hand-Crafted Evaluation (HCE) Heuristics
    4. Implemnt NNUE (The Modern Standard)

For the version 1.0, just implement the 1,2 of bot, else is for later versions.

### TODO:
1. write a debug log inside engine itself so we can see what the bot is doing. 

### PSQT:     
- Use of game-phases, but how do we know the phases ? we use the existing material as an indicator, phase-values
- But, it still does not give any ranges of that phase-values to be in start,middle,end game, WHY? 
- Because it is not a ideal concept, as the engine will treat the almost identicle position very differently just because the inner threshold within the code, got crossed. 
- SO what now ? Use the PeSQT standard, interpolate using the phase-value itself, using the formula
- `eval = (mg_score * phase + eg_score * (24 - phase)) / 24` so that the engine, takes both states in account, not just discardes on entirely based on inner set thresholds.