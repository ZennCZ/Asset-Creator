def NOTE(stage="03 Voxel Model", summary="A summary.", tldr="A tl;dr.", body="", tags="[voxel]", extra=""):
    """A valid note; override any field to break it on purpose."""
    return (f"---\ntags: {tags}\nstage: {stage}\nsummary: {summary}\nupdated: 2026-12-01\n{extra}---\n"
            f"# Title\n\n> [!tldr]\n> {tldr}\n\n{body}\n")
