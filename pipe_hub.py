# Developed by Light-x02
# https://github.com/Light-x02/ComfyUI-Lightx02-Node
from ._pipes import ANY, route_channels

MAX_PAIRS = 30


class PipeHub:
    CATEGORY = "💡Lightx02/Pipes"

    @classmethod
    def INPUT_TYPES(cls):
        # Entrées dynamiques côté UI (in3..inN) gérées en JS ; ici on n’expose que in1/in2
        return {
            "required": {},
            "optional": {
                "pipe_in": ("pipe", {"forceInput": True}),
                "in1": (ANY,),
                "in2": (ANY,),
            },
        }

    # 1er retour = pipe (liste), puis out1..outN => tous en AnyType
    RETURN_TYPES = tuple(["pipe"] + [ANY] * MAX_PAIRS)
    RETURN_NAMES = tuple(["pipe"] + [f"out{i}" for i in range(1, MAX_PAIRS + 1)])
    FUNCTION = "route"

    @classmethod
    def VALIDATE_INPUTS(cls, **_kwargs):
        return True

    def route(self, pipe_in=None, **kwargs):
        return route_channels(pipe_in, kwargs, MAX_PAIRS)


NODE_CLASS_MAPPINGS = {"PipeHub": PipeHub}
NODE_DISPLAY_NAME_MAPPINGS = {"PipeHub": "🔗 Pipe Hub"}

