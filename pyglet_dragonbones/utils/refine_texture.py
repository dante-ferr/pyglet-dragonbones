def refine_texture():
    """Use pixel-art friendly sampling on the currently bound 2D texture."""
    # Imported here so that importing the package never needs a GL context
    # (pyglet.gl connects to a display as soon as it is imported).
    from pyglet.gl import (
        glTexParameteri,
        GL_TEXTURE_2D,
        GL_TEXTURE_MIN_FILTER,
        GL_TEXTURE_MAG_FILTER,
        GL_NEAREST,
        GL_CLAMP_TO_EDGE,
        GL_TEXTURE_WRAP_S,
        GL_TEXTURE_WRAP_T,
    )

    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
