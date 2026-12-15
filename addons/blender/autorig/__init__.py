"""SCFile autorig add-on for Blender.

Builds control rigs and IK chains directly from armatures imported from scfile
models. Install the ``autorig`` folder as a Blender add-on and use the
**SCFile** sidebar tab.
"""

from . import detect, rig
from .rig import (
    ATTACH_CONSTRAINT_PREFIX,
    ATTACH_TARGET_PROPERTY,
    CONSTRAINT_PREFIX,
    CONTROL_BONE_COLLECTION,
    CONTROL_BONE_PREFIX,
    DEFORM_BONE_COLLECTION,
    JIGGLE_MARKER,
    OBJECT_PREFIX,
    PELVIS_CONSTRAINT_NAME,
    ROOT_CONSTRAINT_NAME,
    _attach_mask,
    _detach_mask,
    _fk_property,
    _jiggle_frame_change,
    register,
    unregister,
)


bl_info = {
    "name": "SCFile Autorig",
    "author": "oarer",
    "version": (0, 7, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > SCFile",
    "description": "Generate control rigs, IK chains and jiggle physics from scfile models",
    "category": "Rigging",
}

__all__ = (
    "ATTACH_CONSTRAINT_PREFIX",
    "ATTACH_TARGET_PROPERTY",
    "CONSTRAINT_PREFIX",
    "CONTROL_BONE_COLLECTION",
    "CONTROL_BONE_PREFIX",
    "DEFORM_BONE_COLLECTION",
    "JIGGLE_MARKER",
    "OBJECT_PREFIX",
    "PELVIS_CONSTRAINT_NAME",
    "ROOT_CONSTRAINT_NAME",
    "_attach_mask",
    "_detach_mask",
    "_fk_property",
    "_jiggle_frame_change",
    "detect",
    "register",
    "rig",
    "unregister",
)
