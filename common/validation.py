def validate_positive_int(value, field_name=""):
    """
    Validate that the value is a positive integer.
    """
    try:
        int_value = int(value)
        if int_value < 0:
            raise ValueError(f"{field_name or 'Value'} must be a positive integer.")
        return int_value
    except (TypeError, ValueError):
        raise ValueError(f"{field_name or 'Value'} must be a positive integer.") from None
