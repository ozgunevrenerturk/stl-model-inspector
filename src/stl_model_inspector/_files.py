"""Publish finished temporary files without ever overwriting an existing target."""
import os
import shutil


def publish_new(temporary, target):
    """Move ``temporary`` content to ``target``; raise FileExistsError if it exists.

    A hard link is atomic and refuses to overwrite. exFAT/FAT drives (typical USB
    sticks and SD cards) and some network shares have no hard links, so fall back
    to an exclusive create followed by a copy.
    """
    try:
        os.chmod(temporary, 0o644)  # mkstemp creates private 0600 files
    except OSError:
        pass
    try:
        os.link(temporary, target)
        return
    except FileExistsError:
        raise
    except (OSError, NotImplementedError, AttributeError):
        pass
    with open(target, "xb") as out:
        try:
            with open(temporary, "rb") as source:
                shutil.copyfileobj(source, out)
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            out.close()
            os.unlink(target)
            raise
