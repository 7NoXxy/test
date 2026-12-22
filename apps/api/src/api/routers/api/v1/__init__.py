"""Routes métier ads-pro, version v1.

L'authentification est portée par la gateway Apps (sign-in Studio) ; le groupe le déclare
explicitement, comme l'exige le chargeur de routes.
"""

from fastapi import params

dependencies: tuple[params.Depends, ...] = ()
