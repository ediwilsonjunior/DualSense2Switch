"""Remapeamento: PhysicalState (DualSense) -> ControllerState (Switch), com perfis em JSON.

- `mapper.Mapper`: aplica um perfil (sem I/O).
- `profiles`: modelo e JSON.  `validation`: regras e avisos.  `profile_manager`: CRUD + persistência.
- `legacy`: camada única antiga (compatibilidade e oráculo de regressão).
"""
from .legacy import DEFAULT_KEY_MAP, ButtonMapper, MappingError
from .mapper import Mapper
from .profile_manager import ProfileManager, default_profiles_path
from .profiles import DEFAULT_PROFILE_NAME, Profile, ProfileError, StickConfig, default_profile
from .validation import Issue, validate_profile

__all__ = [
    "DEFAULT_KEY_MAP", "ButtonMapper", "MappingError", "Mapper", "ProfileManager", "default_profiles_path",
    "DEFAULT_PROFILE_NAME", "Profile", "ProfileError", "StickConfig", "default_profile", "Issue", "validate_profile",
]
