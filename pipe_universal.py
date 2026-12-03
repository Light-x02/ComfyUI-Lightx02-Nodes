from comfy_api.latest import io

from ._pipes import route_channels

CHANNELS = 50
PIPE = io.Custom("pipe")


class PipeUniversal(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        # Native Autogrow compacts middle gaps. These socket IDs must survive rewiring.
        return io.Schema(
            node_id="Lightx02PipeUniversal",
            display_name="Pipe Universal",
            category="💡Lightx02/Pipes",
            inputs=[PIPE.Input("pipe_in", optional=True), *(
                io.AnyType.Input(f"in{i}", optional=True) for i in range(1, CHANNELS + 1)
            )],
            outputs=[PIPE.Output("pipe"), *(
                io.AnyType.Output(f"out{i}") for i in range(1, CHANNELS + 1)
            )],
        )

    @classmethod
    def execute(cls, pipe_in=None, **inputs):
        return io.NodeOutput(*route_channels(pipe_in, inputs, CHANNELS))


NODE_CLASS_MAPPINGS = {"Lightx02PipeUniversal": PipeUniversal}
NODE_DISPLAY_NAME_MAPPINGS = {"Lightx02PipeUniversal": "Pipe Universal"}
