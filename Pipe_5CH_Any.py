from ._pipes import FixedPipe


class Pipe_5CH_Any(FixedPipe, channels=5):
    pass


NODE_NAME = "Pipe_5CH_Any"
NODE_DESC = "🔗 Pipe 5CH Any"

NODE_CLASS_MAPPINGS = {
   NODE_NAME: Pipe_5CH_Any
}

NODE_DISPLAY_NAME_MAPPINGS = {
    NODE_NAME: NODE_DESC
}
