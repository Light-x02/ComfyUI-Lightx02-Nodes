from ._pipes import FixedPipe


class Pipe_40CH_Any(FixedPipe, channels=40):
    pass


NODE_NAME = "Pipe_40CH_Any"
NODE_DESC = "🔗 Pipe 40CH Any"

NODE_CLASS_MAPPINGS = {
   NODE_NAME: Pipe_40CH_Any
}

NODE_DISPLAY_NAME_MAPPINGS = {
    NODE_NAME: NODE_DESC
}
