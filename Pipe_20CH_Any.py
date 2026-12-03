from ._pipes import FixedPipe


class Pipe_20CH_Any(FixedPipe, channels=20):
    pass


NODE_NAME = "Pipe_20CH_Any"
NODE_DESC = "🔗 Pipe 20CH Any"

NODE_CLASS_MAPPINGS = {
   NODE_NAME: Pipe_20CH_Any
}

NODE_DISPLAY_NAME_MAPPINGS = {
    NODE_NAME: NODE_DESC
}
