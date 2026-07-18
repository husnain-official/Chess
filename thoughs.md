### Front-End
First implement the front end in python using prebuild libraries `pygames` and then connect it with the engine using `subprocesses`.   
Once it is implemented in that, we can move to a bit more professional approach and implement the entire frontend in `html/css/js`. 


### Thinking
En-passnt:  what it is: a move that a pawn can make when certain conditions are met. 
            It is to be noted that the move made, is still inside the normal movement of the pawn and not outside of it. 
    Conditions:
            A pawn to the diagonal must have taken a double jump, then the pawn is allowed to cut its path and 
            eliminate it midway through, ending at the diagonal one above/below its original position.
        
    How to identify if a double jump was made ? 
    *** Move-01
    1. confirm identity as a pawn 
    2. for white or black color
    3. check if final position was (-2,0) or (2,0) the original position.

    How to allow that the diagonal as a valid move ? 
    1. Go to the existing function where the pseudo valid, moves are calculated
    2. Make a bool which it will receive as a parameter, with false as a pre-set value, incase of it not being fed when called
    3. If the bool is true -> En-passnt is a valid option 
    4. Then set (start_x + direction ,start_y + ? )
    4.1  New idea -> instead of passing a boolean, pass the last move 
    4.2  Check if it was a a (start_x + 2*direction, start_y) -> here direction will be -(direction), as last move was by a opposite color
    4.3  If no then just skip this block
    4.4  Else, the square (start_x + direction, start_y) Note: here start_y is the start_y of the last move, not of current pawn 
    4.5 Easy to think, now code it :< 