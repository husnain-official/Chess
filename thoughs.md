### Front-End
First implement the front end in python using prebuild libraries `pygames` and then connect it with the engine using `subprocesses`.   
Once it is implemented in that, we can move to a bit more professional approach and implement the entire frontend in `html/css/js`. 


### Thinking:
1. 
in generate_pawn_moves:         It is being deduced that the last move was a double step or not, it can be done by adding another entry in the 'Move' dataclass named "was_double_forward"
2. 

### DONE:
1. 
All generation functions now generate full - proper 'Moves' and return them.
Generate_pawn_valid_moves       -> now includes all cases en-passant, promotion
Generate_king_valid_moves       -> now includes all cases castling
- **Todo**      Update the is_castling_allowed and other functions used by generation functions to use the cache'd datam.

2. 
Now board mutation is done by only 2 functions apply_move and revert_move, TODO: update the board mutation everywhere to this 
