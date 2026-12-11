class LabFault(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def required(record, key):
    if key not in record:
        raise LabFault('input', f'missing {key}')
    return record[key]


def whole(value, key, minimum=0, maximum=10**9):
    if type(value) is not int or not minimum <= value <= maximum:
        raise LabFault('input', f'{key} is outside [{minimum}, {maximum}]')
    return value


def checked_list(value, key, low, high):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise LabFault('input', f'{key} requires {low}–{high} entries')
    if not all(isinstance(item, dict) for item in value):
        raise LabFault('input', f'{key} entries must be objects')
    return value
