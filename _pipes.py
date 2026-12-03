from .anytype import AnyType

ANY = AnyType("*")


def pipe_value(pipe, index):
    if isinstance(pipe, dict):
        key = f"any{index}"
        return pipe[key] if key in pipe else pipe.get(f"slot{index}")
    if isinstance(pipe, (list, tuple)) and index <= len(pipe):
        return pipe[index - 1]
    return None


def route_channels(pipe, inputs, count):
    values = []
    for i in range(1, count + 1):
        value = inputs.get(f"in{i}")
        values.append(pipe_value(pipe, i) if value is None else value)
    return (values, *values)


class FixedPipe:
    FUNCTION = "execute"
    CATEGORY = "💡Lightx02/Pipes"

    def __init_subclass__(cls, *, channels):
        super().__init_subclass__()
        cls.channels = tuple(f"any{i}" for i in range(1, channels + 1))
        cls.RETURN_NAMES = ("pipe", *cls.channels)
        cls.RETURN_TYPES = ("pipe",) + (ANY,) * channels

    @classmethod
    def INPUT_TYPES(cls):
        optional = {"pipe": ("pipe",)}
        optional.update({name: (ANY, {"forceInput": True}) for name in cls.channels})
        return {"required": {}, "optional": optional, "hidden": {}}

    def execute(self, pipe=None, **kwargs):
        result = {}
        for index, name in enumerate(self.channels, 1):
            value = kwargs.get(name)
            result[name] = pipe_value(pipe, index) if value is None else value
        return (result, *result.values())
