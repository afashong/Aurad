"""
OpenAPI documentation endpoints.

GET /api/docs/        — Swagger UI (open in dev; super_admin only in production)
GET /api/docs/spec    — Raw OpenAPI 3.0 YAML spec (always accessible to authenticated users)
"""
import os
import yaml
from flask import Blueprint, jsonify, current_app, Response, abort, send_from_directory

from ..middleware.auth import require_auth
from ..constants import UserRole

docs_bp = Blueprint('docs', __name__)

_SPEC_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'openapi.yaml')
# Swagger UI assets downloaded at image build time — no CDN needed at runtime.
_SWAGGER_STATIC = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'swagger-ui')
_spec_cache: dict | None = None


def _load_spec() -> dict:
    global _spec_cache
    if _spec_cache is None:
        with open(_SPEC_PATH, 'r', encoding='utf-8') as f:
            _spec_cache = yaml.safe_load(f)
    return _spec_cache


@docs_bp.route('/assets/<path:filename>')
def swagger_assets(filename):
    """Serve bundled Swagger UI static assets (no CDN required)."""
    return send_from_directory(_SWAGGER_STATIC, filename)


@docs_bp.route('/spec', methods=['GET'])
@require_auth
def get_spec():
    """Return the OpenAPI 3.0 spec as JSON. Requires authentication."""
    spec = _load_spec()
    return jsonify(spec)


@docs_bp.route('/', methods=['GET'])
@docs_bp.route('', methods=['GET'])
def swagger_ui():
    """
    Serve Swagger UI.

    Production: only super_admin may view docs.
    Development: open to all.
    """
    if current_app.config.get('FLASK_ENV') == 'production':
        from flask import g
        from ..middleware.auth import _authenticate_request
        err = _authenticate_request()
        if err:
            return err
        if not g.current_user or g.current_user.role != UserRole.SUPER_ADMIN:
            abort(403)

    spec_url = '/api/docs/spec'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AURA API Docs</title>
  <link rel="stylesheet" href="/api/docs/assets/swagger-ui.css">
  <style>
    body {{ margin: 0; }}
    .topbar {{ display: none !important; }}
  </style>
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="/api/docs/assets/swagger-ui-bundle.js"></script>
  <script>
    SwaggerUIBundle({{
      url: "{spec_url}",
      dom_id: "#swagger-ui",
      presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
      layout: "BaseLayout",
      requestInterceptor: (req) => {{
        const token = localStorage.getItem("aura_token");
        if (token) req.headers["Authorization"] = "Bearer " + token;
        return req;
      }}
    }});
  </script>
</body>
</html>"""
    return Response(html, mimetype='text/html')
