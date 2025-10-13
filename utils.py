def format_eval(eval_dict):
    """Format evaluation dictionary into readable string"""
    if eval_dict.get('mate') is not None:
        mate_in = eval_dict['mate']
        if mate_in > 0:
            return f"White mates in {mate_in}"
        else:
            return f"Black mates in {abs(mate_in)}"
    else:
        score = eval_dict.get('score', 0)
        if score is None:
            score = 0
        pawns = score / 100
        if pawns > 0:
            return f"White +{pawns:.1f}"
        elif pawns < 0:
            return f"Black +{abs(pawns):.1f}"
        else:
            return "Equal"