from ._pipes import FixedPipe


class Pipe_30CH_Any(FixedPipe, channels=30):
    pass


NODE_NAME = "Pipe_30CH_Any"
NODE_DESC = "🔗 Pipe 30CH Any"

NODE_CLASS_MAPPINGS = {
   NODE_NAME: Pipe_30CH_Any
}

NODE_DISPLAY_NAME_MAPPINGS = {
    NODE_NAME: NODE_DESC
}
