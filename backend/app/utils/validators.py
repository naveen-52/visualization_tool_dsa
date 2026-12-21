MAX_GRAPH_VERTICES = 60
MAX_MST_VERTICES = 30


def validate_weight_matrix(matrix):
    n = len(matrix)

    for row in matrix:
        if len(row) != n:
            raise ValueError("Matrix must be square.")

    for i in range(n):
        for j in range(n):
            if matrix[i][j] != matrix[j][i]:
                raise ValueError("Matrix must be symmetric.")


def validate_graph_matrix(matrix, min_vertices=2, max_vertices=MAX_GRAPH_VERTICES):
    """Validates that matrix is a square list of numeric rows within vertex bounds."""
    if not isinstance(matrix, list):
        raise ValueError("Matrix must be a 2D list.")
    n = len(matrix)
    if n < min_vertices or n > max_vertices:
        raise ValueError(f"Vertex count must be between {min_vertices} and {max_vertices}.")
    for row in matrix:
        if not isinstance(row, list) or len(row) != n:
            raise ValueError("Matrix must be square.")
        for val in row:
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ValueError("Matrix entries must be numeric.")
    return n


def validate_int_param(value, name="parameter", min_val=None, max_val=None):
    """Strictly parses an integer parameter without accepting booleans or non-numeric strings."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid {name}.")
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and value.strip().lstrip("-").isdigit():
        parsed = int(value.strip())
    else:
        raise ValueError(f"Invalid {name}: expected integer.")
    if min_val is not None and parsed < min_val:
        raise ValueError(f"{name} must be >= {min_val}.")
    if max_val is not None and parsed > max_val:
        raise ValueError(f"{name} must be <= {max_val}.")
    return parsed
