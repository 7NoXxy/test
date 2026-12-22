"""Settings Shopify : boutique et token Admin API (lecture seule).

Les deux se remplissent depuis les secrets workspace ``SHOPIFY_STORE_URL`` et
``SHOPIFY_ADMIN_TOKEN`` en déploiement (:class:`WorkspaceSecret`) ; en local, via
l'environnement ou le ``.env`` racine.
"""

from typing import Annotated

from env import BaseEnv, WorkspaceSecret


class Env(BaseEnv):
    # URL de la boutique, ex. https://ma-boutique.myshopify.com. Seule une URL https est acceptée :
    # le token Admin API n'est jamais envoyé à un autre hôte.
    shopify_store_url: Annotated[str | None, WorkspaceSecret()] = None
    shopify_admin_token: Annotated[str | None, WorkspaceSecret()] = None


env = Env()
