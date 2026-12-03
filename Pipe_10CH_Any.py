from ._pipes import FixedPipe


class Pipe_10CH_Any(FixedPipe, channels=10):
    pass


NODE_NAME = "Pipe_10CH_Any"
NODE_DESC = "🔗 Pipe 10CH Any"

NODE_CLASS_MAPPINGS = {
   NODE_NAME: Pipe_10CH_Any
}

NODE_DISPLAY_NAME_MAPPINGS = {
    NODE_NAME: NODE_DESC
}
