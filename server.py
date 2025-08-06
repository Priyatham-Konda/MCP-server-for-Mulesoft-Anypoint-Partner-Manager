import os, functools
import requests
import json
import sys
from typing import Dict, Any, List, Optional
import dotenv

# ── load environment variables ───────────────────────────────────────────────
env = dotenv.load_dotenv()

# ── embedded credentials for Anypoint Platform ────────────────────────────────
ANYPOINT_CLIENT_ID = env.get("ANYPOINT_CLIENT_ID")
ANYPOINT_CLIENT_SECRET = env.get("ANYPOINT_CLIENT_SECRET")
ANYPOINT_ORG_ID = env.get("ANYPOINT_ORG_ID")
ANYPOINT_ENV_ID = env.get("ANYPOINT_ENV_ID")

# ── helper: create a single cached Anypoint connection ───────────────────────
@functools.lru_cache(maxsize=1)
def anypoint_conn():
    """Create and cache Anypoint Platform connection with OAuth2 token."""
    # Get access token
    token_url = "https://anypoint.mulesoft.com/accounts/api/v2/oauth2/token"
    token_data = {
        "grant_type": "client_credentials",
        "client_id": ANYPOINT_CLIENT_ID,
        "client_secret": ANYPOINT_CLIENT_SECRET
    }
    
    response = requests.post(token_url, data=token_data)
    if response.status_code != 200:
        raise Exception(f"Failed to get access token: {response.text}")
    
    token_info = response.json()
    access_token = token_info["access_token"]
    
    return {
        "access_token": access_token,
        "headers": {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
    }

# ── helper: make authenticated API calls ─────────────────────────────────────
def api_call(endpoint: str, method: str = "GET", data: Dict[str, Any] | None = None, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Make authenticated API call to Anypoint Platform."""
    conn = anypoint_conn()
    base_url = "https://anypoint.mulesoft.com"
    url = f"{base_url}{endpoint}"
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=conn["headers"], params=params)
        elif method.upper() == "POST":
            response = requests.post(url, headers=conn["headers"], json=data, params=params)
        else:
            raise Exception(f"Unsupported HTTP method: {method}")
        
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"API call failed: {response.status_code} - {response.text}"}
    
    except Exception as e:
        return {"error": f"API call failed: {str(e)}"}

# ── JSON-RPC 2.0 server implementation ──────────────────────────────────────
class AnypointPartnerMCPServer:
    def __init__(self):
        self.tools = {
            "test_connection": self.test_connection,
            "get_partners": self.get_partners,
            "get_partners_paginated": self.get_partners_paginated,
            "get_partners_summary": self.get_partners_summary,
            "get_partner_by_id": self.get_partner_by_id,
            "search_partners": self.search_partners,
            "create_partner": self.create_partner,
            "save_partners_to_db": self.save_partners_to_db,
            "get_partners_from_db": self.get_partners_from_db,
            "get_recent_partners": self.get_recent_partners,  # NEW METHOD
            "get_file_format_versions": self.get_file_format_versions,  # RENAMED TOOL
            "get_file_format_document_types": self.get_file_format_document_types,  # NEW TOOL
            "get_identifier_types": self.get_identifier_types,  # NEW TOOL
            "create_partner_identifier": self.create_partner_identifier,  # NEW TOOL
            "create_x12_message_type": self.create_x12_message_type,  # NEW TOOL
            "create_json_message_type": self.create_json_message_type,  # NEW TOOL
            "create_endpoint": self.create_endpoint,  # NEW TOOL
            "get_endpoints": self.get_endpoints,  # NEW TOOL
            "get_filtered_identifier_types": self.get_filtered_identifier_types,  # NEW TOOL
            "create_message_flow": self.create_message_flow,  # RENAMED TOOL
        }
    
    def handle_request(self, request: Dict) -> Optional[Dict]:
        """Handle JSON-RPC 2.0 request."""
        # Handle malformed requests
        if not isinstance(request, dict):
            return {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Invalid Request"}, "id": None}
        
        request_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})
        
        # Validate JSON-RPC format
        if "jsonrpc" not in request or request["jsonrpc"] != "2.0":
            return {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Invalid Request"}, "id": request_id}
        
        if not method:
            return {"jsonrpc": "2.0", "error": {"code": -32600, "message": "Invalid Request"}, "id": request_id}
        
        # Handle different method types
        if method == "initialize":
            return self.handle_initialize(request_id, params)
        elif method == "tools/list":
            return self.handle_list_tools(request_id)
        elif method == "tools/call":
            return self.handle_call_tool(request_id, params)
        elif method == "resources/list":
            return self.handle_list_resources(request_id)
        elif method == "prompts/list":
            return self.handle_list_prompts(request_id)
        elif method == "notifications/initialized":
            # Notifications don't require responses
            return None
        else:
            return {"jsonrpc": "2.0", "error": {"code": -32601, "message": f"Method not found: {method}"}, "id": request_id}
    
    def handle_initialize(self, request_id: Any, params: Dict) -> Dict:
        """Handle initialize request."""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "anypoint-partner-mcp-server",
                    "version": "1.0.0"
                }
            }
        }
    
    def handle_list_tools(self, request_id: Any) -> Dict:
        """Handle tools/list request."""
        tools = []
        for name, func in self.tools.items():
            # Get function signature for better parameter definition
            if name == "get_partner_by_id":
                schema = {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "string", "description": "The ID of the partner to retrieve"}
                    },
                    "required": ["partner_id"]
                }
            elif name == "get_partners_paginated":
                schema = {
                    "type": "object",
                    "properties": {
                        "page": {"type": "integer", "description": "Page number (1-based)", "default": 1},
                        "limit": {"type": "integer", "description": "Number of partners per page", "default": 20}
                    },
                    "required": []
                }
            elif name == "search_partners":
                schema = {
                    "type": "object",
                    "properties": {
                        "search_term": {"type": "string", "description": "Search term to filter partners by name"},
                        "limit": {"type": "integer", "description": "Maximum number of results", "default": 50}
                    },
                    "required": []
                }
            elif name == "create_partner":
                schema = {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Partner name"},
                        "description": {"type": "string", "description": "Partner description"},
                        "website_url": {"type": "string", "description": "Partner website URL"},
                        "environment_id": {"type": "string", "description": "Environment ID"},
                        "host_flag": {"type": "boolean", "description": "Host flag"},
                        "partner_type": {"type": "string", "description": "Partner type"}
                    },
                    "required": ["name"]
                }
            elif name == "get_recent_partners":
                schema = {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Maximum number of recent partners to return", "default": 10}
                    },
                    "required": []
                }
            elif name == "get_file_format_versions":
                schema = {
                    "type": "object",
                    "properties": {
                        "format": {"type": "string", "description": "File format (e.g., X12, EDIFACT, XML, JSON, CSV)"}
                    },
                    "required": ["format"]
                }
            elif name == "get_file_format_document_types":
                schema = {
                    "type": "object",
                    "properties": {
                        "format": {"type": "string", "description": "File format (e.g., X12, EDIFACT, XML, JSON, CSV)"},
                        "version_id": {"type": "string", "description": "ID of the file format version"}
                    },
                    "required": ["format", "version_id"]
                }
            elif name == "get_identifier_types":
                schema = {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Maximum number of identifier types to return (default 20)", "default": 20},
                        "page": {"type": "integer", "description": "Page number (1-based, default 1)", "default": 1},
                        "filter": {"type": "string", "description": "Filter string to match type, qualifier, or name (optional)"}
                    },
                    "required": []
                }
            elif name == "create_partner_identifier":
                schema = {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "string", "description": "Partner ID (required)"},
                        "identifierTypeQualifierId": {"type": "string", "description": "Identifier Type Qualifier ID (required)"},
                        "code": {"type": "string", "description": "Code (e.g., ZZ, GS, etc.) (required)"},
                        "value": {"type": "string", "description": "Identifier value (required)"}
                    },
                    "required": ["partner_id", "identifierTypeQualifierId", "code", "value"]
                }
            elif name == "create_x12_message_type":
                schema = {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "string", "description": "Partner ID (required)"},
                        "name": {"type": "string", "description": "Document name (required)"},
                        "isStandard": {"type": "boolean", "description": "Is standard document type (required, usually true for X12)"},
                        "ediDocumentTypeId": {"type": "string", "description": "EDI Document Type ID (required)"},
                        "documentTypeRole": {"type": "string", "description": "Document type role (RECEIVE/SEND, required)"},
                        "documentFlowDirection": {"type": "string", "description": "Document flow direction (INBOUND/OUTBOUND, required)"},
                        "messageDataScript": {"type": "string", "description": "Base64-encoded DataWeave script (required)"},
                        "customAttributes": {"type": "array", "description": "Custom attributes (optional)", "items": {"type": "object"}}
                    },
                    "required": ["partner_id", "name", "isStandard", "ediDocumentTypeId", "documentTypeRole", "documentFlowDirection", "messageDataScript"]
                }
            elif name == "create_json_message_type":
                schema = {
                    "type": "object",
                    "properties": {
                        "partner_id": {"type": "string", "description": "Partner ID (required)"},
                        "schemaType": {"type": "string", "description": "Schema type (required)"},
                        "schemaContent": {"type": "string", "description": "Base64-encoded schema content (required)"},
                        "schemaFileName": {"type": "string", "description": "Schema file name (required)"},
                        "ediDocumentTypeId": {"type": "string", "description": "EDI Document Type ID (required)"},
                        "name": {"type": "string", "description": "Document name (required)"},
                        "isStandard": {"type": "boolean", "description": "Is standard document type (required, usually false for JSON)"},
                        "documentTypeRole": {"type": "string", "description": "Document type role (RECEIVE/SEND, required)"},
                        "documentFlowDirection": {"type": "string", "description": "Document flow direction (INBOUND/OUTBOUND, required)"},
                        "messageDataScript": {"type": "string", "description": "Base64-encoded DataWeave script (required)"},
                        "customAttributes": {"type": "array", "description": "Custom attributes (optional)", "items": {"type": "object"}}
                    },
                    "required": ["partner_id", "schemaType", "schemaContent", "schemaFileName", "ediDocumentTypeId", "name", "isStandard", "documentTypeRole", "documentFlowDirection", "messageDataScript"]
                }
            elif name == "create_endpoint":
                schema = {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Endpoint name (required)"},
                        "description": {"type": "string", "description": "Endpoint description (required)"},
                        "environmentId": {"type": "string", "description": "Environment ID (required)"},
                        "endpointTypeId": {"type": "string", "description": "Endpoint Type ID (required)"},
                        "partnerId": {"type": "string", "description": "Partner ID (required)"},
                        "deployment": {"type": ["object", "null"], "description": "Deployment config (optional)"},
                        "endpointRole": {"type": "string", "description": "Endpoint role (RECEIVE/SEND, required)"},
                        "endpointType": {"type": "string", "description": "Endpoint type (sftp, http, ftp, etc., required)"},
                        "config": {"type": "object", "description": "Endpoint config object (required)"}
                    },
                    "required": ["name", "description", "environmentId", "endpointTypeId", "partnerId", "endpointRole", "endpointType", "config"]
                }
            elif name == "get_endpoints":
                schema = {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Maximum number of endpoints to return (default 10)", "default": 10},
                        "page": {"type": "integer", "description": "Page number (1-based, default 1)", "default": 1}
                    },
                    "required": []
                }
            elif name == "get_filtered_identifier_types":
                schema = {
                    "type": "object",
                    "properties": {
                        "filter": {"type": "string", "description": "Filter string to match type, qualifier, or name (optional)"},
                        "limit": {"type": "integer", "description": "Maximum number of identifier types to return (default 10)", "default": 10},
                        "page": {"type": "integer", "description": "Page number (1-based, default 1)", "default": 1}
                    },
                    "required": []
                }
            elif name == "create_message_flow":
                schema = {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Message flow name (required)"},
                        "direction": {"type": "string", "description": "Direction (INBOUND/OUTBOUND, required)"},
                        "partnerFromId": {"type": "string", "description": "Partner From ID (required)"},
                        "partnerToId": {"type": "string", "description": "Partner To ID (required)"},
                        "configurations": {"type": "array", "description": "Configurations array (required)", "items": {"type": "object"}}
                    },
                    "required": ["name", "direction", "partnerFromId", "partnerToId", "configurations"]
                }
            elif name in ["save_partners_to_db", "get_partners_from_db"]:
                schema = {
                    "type": "object",
                    "properties": {
                        "limit": {"type": "integer", "description": "Maximum number of partners to process", "default": 100}
                    },
                    "required": []
                }
            else:
                schema = {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            tools.append({
                "name": name,
                "description": func.__doc__ or f"Tool: {name}",
                "inputSchema": schema
            })
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": tools}
        }
    
    def handle_list_resources(self, request_id: Any) -> Dict[str, Any]:
        """Handle resources/list request."""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"resources": []}
        }
    
    def handle_list_prompts(self, request_id: Any) -> Dict[str, Any]:
        """Handle prompts/list request."""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"prompts": []}
        }
    
    def handle_call_tool(self, request_id: Any, params: Dict) -> Dict[str, Any]:
        """Handle tools/call request."""
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        if name not in self.tools:
            return {
                "jsonrpc": "2.0",
                "error": {"code": -32601, "message": f"Tool '{name}' not found"},
                "id": request_id
            }
        
        try:
            result = self.tools[name](**arguments)
            # Limit response size to prevent the error
            result_str = json.dumps(result, indent=2)
            if len(result_str) > 50000:  # 50KB limit
                # Truncate the response and add a warning
                truncated_result = {
                    "warning": "Response truncated due to size limit",
                    "original_size": len(result_str),
                    "truncated_data": result_str[:45000] + "...\n[TRUNCATED]"
                }
                result_str = json.dumps(truncated_result, indent=2)
            
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"content": [{"type": "text", "text": result_str}]}
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": f"Tool execution failed: {str(e)}"},
                "id": request_id
            }
    
    # ── TOOLS ─────────────────────────────────────────────────────────────────
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to Anypoint Platform and return authentication status."""
        try:
            # Test with a simple API call
            result = api_call("/accounts/api/me")
            if "error" in result:
                return {"success": False, "error": result["error"]}
            return {"success": True, "user": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_partners_summary(self) -> Dict[str, Any]:
        """Get a summary of partners without full details to avoid size limits."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            
            # Handle different response formats
            if isinstance(result, list):
                partners = result
            else:
                partners = result.get("partners", result.get("data", []))
            
            # Create summary with minimal data
            summary = []
            for partner in partners:
                summary.append({
                    "id": partner.get("id"),
                    "name": partner.get("name"),
                    "type": partner.get("partnerType", partner.get("type")),
                    "status": partner.get("status"),
                    "created_date": partner.get("createdDate")
                })
            
            return {
                "success": True,
                "partners_summary": summary,
                "total_count": len(partners),
                "message": "Use get_partner_by_id to get full details for specific partners"
            }
        except Exception as e:
            return {"error": f"Failed to get partners summary: {str(e)}"}
    
    def get_recent_partners(self, limit: int = 10) -> Dict[str, Any]:
        """Get recently created partners sorted by creation date."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            
            # Handle different response formats
            if isinstance(result, list):
                partners = result
            else:
                partners = result.get("partners", result.get("data", []))
            
            # Sort by creation date (most recent first)
            partners_with_dates = []
            for partner in partners:
                created_date = partner.get("createdDate")
                if created_date:
                    partners_with_dates.append({
                        "id": partner.get("id"),
                        "name": partner.get("name"),
                        "type": partner.get("partnerType", partner.get("type")),
                        "status": partner.get("status"),
                        "created_date": created_date,
                        "description": partner.get("description", "")[:100] + "..." if len(partner.get("description", "")) > 100 else partner.get("description", "")
                    })
            
            # Sort by creation date (newest first)
            partners_with_dates.sort(key=lambda x: x["created_date"], reverse=True)
            
            # Return only the requested number
            recent_partners = partners_with_dates[:limit]
            
            return {
                "success": True,
                "recent_partners": recent_partners,
                "count": len(recent_partners),
                "total_partners": len(partners),
                "message": f"Showing {len(recent_partners)} most recently created partners"
            }
        except Exception as e:
            return {"error": f"Failed to get recent partners: {str(e)}"}
    
    def get_file_format_versions(self, format: str) -> Dict[str, Any]:
        """Get file format versions for a given format (e.g., X12, EDIFACT, XML, JSON, CSV)."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/ediFormats/{format}/ediFormatVersions"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            # Return the list of versions in the sample payload structure
            if isinstance(result, list):
                versions = result
            else:
                versions = result.get("ediFormatVersions", result.get("data", []))
            summary = [
                {
                    "id": v.get("id"),
                    "formatType": v.get("formatType", format),
                    "version": v.get("version"),
                    "description": v.get("description", ""),
                    "label": v.get("label", v.get("version", ""))
                }
                for v in versions
            ]
            return {
                "success": True,
                "format": format,
                "versions": summary,
                "count": len(summary)
            }
        except Exception as e:
            return {"error": f"Failed to get file format versions: {str(e)}"}
    
    def get_file_format_document_types(self, format: str, version_id: str) -> Dict[str, Any]:
        """Get document types for a given file format and version."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/ediFormats/{format}/ediFormatVersions/{version_id}/ediDocumentTypes"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            # Return the list of document types (id, name, description, etc.)
            if isinstance(result, list):
                doc_types = result
            else:
                doc_types = result.get("ediDocumentTypes", result.get("data", []))
            summary = [
                {
                    "id": d.get("id"),
                    "name": d.get("name"),
                    "description": d.get("description", ""),
                    "label": d.get("label", d.get("name", "")),
                    "status": d.get("status", "")
                }
                for d in doc_types
            ]
            return {
                "success": True,
                "format": format,
                "version_id": version_id,
                "document_types": summary,
                "count": len(summary)
            }
        except Exception as e:
            return {"error": f"Failed to get file format document types: {str(e)}"}
    
    def get_identifier_types(self, limit: int = 20, page: int = 1, filter: str = "") -> Dict[str, Any]:
        """Fetch identifier types and their qualifiers for the configured organization and environment, with pagination and optional filtering by type or qualifier."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/identifierTypes"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            # Extract identifier types
            if isinstance(result, list):
                identifier_types = result
            else:
                identifier_types = result.get("identifierTypes", result.get("data", []))
            # Apply filtering if filter is provided
            if filter:
                filter_lower = filter.lower()
                identifier_types = [
                    it for it in identifier_types
                    if filter_lower in (it.get("type", "") + it.get("qualifier", "") + it.get("name", "")).lower()
                ]
            # Pagination
            offset = (page - 1) * limit
            paged = identifier_types[offset:offset+limit]
            return {
                "success": True,
                "identifier_types": paged,
                "count": len(paged),
                "total": len(identifier_types),
                "page": page,
                "limit": limit,
                "filter": filter,
                "message": f"Showing {len(paged)} of {len(identifier_types)} identifier types (filtered by '{filter}')"
            }
        except Exception as e:
            return {"error": f"Failed to fetch identifier types: {str(e)}"}
    
    def get_filtered_identifier_types(self, filter: str = "", limit: int = 10, page: int = 1) -> Dict[str, Any]:
        """Fetch filtered identifier types with pagination (default limit 10), for LLM-friendly responses."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/identifierTypes"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            # Extract identifier types
            if isinstance(result, list):
                identifier_types = result
            else:
                identifier_types = result.get("identifierTypes", result.get("data", []))
            # Apply filtering if filter is provided
            if filter:
                filter_lower = filter.lower()
                identifier_types = [
                    it for it in identifier_types
                    if filter_lower in (it.get("type", "") + it.get("qualifier", "") + it.get("name", "")).lower()
                ]
            # Pagination
            offset = (page - 1) * limit
            paged = identifier_types[offset:offset+limit]
            return {
                "success": True,
                "identifier_types": paged,
                "count": len(paged),
                "total": len(identifier_types),
                "page": page,
                "limit": limit,
                "filter": filter,
                "message": f"Showing {len(paged)} of {len(identifier_types)} identifier types (filtered by '{filter}')"
            }
        except Exception as e:
            return {"error": f"Failed to fetch filtered identifier types: {str(e)}"}
    
    def create_partner_identifier(self, partner_id: str, identifierTypeQualifierId: str, code: str, value: str) -> Dict[str, Any]:
        """Create an identifier for a partner."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners/{partner_id}/identifiers"
            payload = {
                "identifierTypeQualifierId": identifierTypeQualifierId,
                "code": code,
                "value": value
            }
            result = api_call(endpoint, method="POST", data=payload)
            if "error" in result:
                return {"error": result["error"]}
            return {"success": True, "partner_id": partner_id, "identifier": result}
        except Exception as e:
            return {"error": f"Failed to create partner identifier: {str(e)}"}
    
    def create_x12_message_type(self, partner_id: str, name: str, isStandard: bool, ediDocumentTypeId: str, documentTypeRole: str, documentFlowDirection: str, messageDataScript: str, customAttributes: Optional[list] = None) -> Dict[str, Any]:
        """Create a message type (document) for a partner in X12 format."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners/{partner_id}/documents"
            payload = {
                "name": name,
                "isStandard": isStandard,
                "ediDocumentTypeId": ediDocumentTypeId,
                "documentTypeRole": documentTypeRole,
                "documentFlowDirection": documentFlowDirection,
                "messageDataScript": messageDataScript
            }
            if customAttributes is not None:
                payload["customAttributes"] = customAttributes
            result = api_call(endpoint, method="POST", data=payload)
            if "error" in result:
                return {"error": result["error"]}
            return {"success": True, "partner_id": partner_id, "document": result}
        except Exception as e:
            return {"error": f"Failed to create X12 message type: {str(e)}"}
    
    def create_json_message_type(self, partner_id: str, schemaType: str, schemaContent: str, schemaFileName: str, ediDocumentTypeId: str, name: str, isStandard: bool, documentTypeRole: str, documentFlowDirection: str, messageDataScript: str, customAttributes: Optional[list] = None) -> Dict[str, Any]:
        """Create a message type (document) for a partner in JSON format."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners/{partner_id}/documents"
            payload = {
                "schemaType": schemaType,
                "schemaContent": schemaContent,
                "schemaFileName": schemaFileName,
                "ediDocumentTypeId": ediDocumentTypeId,
                "name": name,
                "isStandard": isStandard,
                "documentTypeRole": documentTypeRole,
                "documentFlowDirection": documentFlowDirection,
                "messageDataScript": messageDataScript
            }
            if customAttributes is not None:
                payload["customAttributes"] = customAttributes
            result = api_call(endpoint, method="POST", data=payload)
            if "error" in result:
                return {"error": result["error"]}
            return {"success": True, "partner_id": partner_id, "document": result}
        except Exception as e:
            return {"error": f"Failed to create JSON message type: {str(e)}"}
    
    def create_endpoint(self, name: str, description: str, environmentId: str, endpointTypeId: str, partnerId: str, endpointRole: str, endpointType: str, config: dict, deployment: Any = None) -> Dict[str, Any]:
        """Create an endpoint (SFTP, HTTP, FTP, etc.) for a partner."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/endpoints"
            payload = {
                "name": name,
                "description": description,
                "environmentId": environmentId,
                "endpointTypeId": endpointTypeId,
                "partnerId": partnerId,
                "deployment": deployment,
                "endpointRole": endpointRole,
                "endpointType": endpointType,
                "config": config
            }
            result = api_call(endpoint, method="POST", data=payload)
            if "error" in result:
                return {"error": result["error"]}
            return {"success": True, "endpoint": result}
        except Exception as e:
            return {"error": f"Failed to create endpoint: {str(e)}"}
    
    def get_endpoints(self, limit: int = 10, page: int = 1) -> Dict[str, Any]:
        """Fetch endpoints for the organization/environment, paginated and sorted by most recent."""
        try:
            # Calculate offset for pagination
            offset = (page - 1) * limit
            params = {"offset": offset, "limit": limit}
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/endpoints"
            result = api_call(endpoint, params=params)
            if "error" in result:
                return {"error": result["error"]}
            # Handle different response formats
            if isinstance(result, list):
                endpoints = result
            else:
                endpoints = result.get("endpoints", result.get("data", []))
            # Sort by creation date descending if available
            endpoints.sort(key=lambda x: x.get("createdDate", ""), reverse=True)
            # Return only the requested number
            paged_endpoints = endpoints[:limit]
            return {
                "success": True,
                "endpoints": paged_endpoints,
                "count": len(paged_endpoints),
                "total": len(endpoints),
                "page": page,
                "limit": limit,
                "message": f"Showing {len(paged_endpoints)} most recent endpoints"
            }
        except Exception as e:
            return {"error": f"Failed to fetch endpoints: {str(e)}"}
    
    def get_partners_paginated(self, page: int = 1, limit: int = 20) -> Dict[str, Any]:
        """Get partners with pagination to handle large datasets."""
        try:
            # Calculate offset
            offset = (page - 1) * limit
            
            # Add pagination parameters if supported by the API
            params = {
                "offset": offset,
                "limit": limit
            }
            
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners"
            result = api_call(endpoint, params=params)
            
            if "error" in result:
                # If pagination params not supported, get all and slice
                result = api_call(endpoint)
                if "error" in result:
                    return {"error": result["error"]}
                
                # Handle different response formats
                if isinstance(result, list):
                    all_partners = result
                else:
                    all_partners = result.get("partners", result.get("data", []))
                
                # Manual pagination
                total_partners = len(all_partners)
                partners = all_partners[offset:offset + limit]
                
                return {
                    "success": True,
                    "partners": partners,
                    "pagination": {
                        "page": page,
                        "limit": limit,
                        "total_count": total_partners,
                        "total_pages": (total_partners + limit - 1) // limit,
                        "has_next": offset + limit < total_partners,
                        "has_previous": page > 1
                    }
                }
            
            # Handle API response with pagination
            if isinstance(result, list):
                partners = result
                total_count = len(partners)  # This might not be accurate for paginated results
            else:
                partners = result.get("partners", result.get("data", []))
                total_count = result.get("totalCount", len(partners))
            
            return {
                "success": True,
                "partners": partners,
                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total_count": total_count,
                    "total_pages": (total_count + limit - 1) // limit,
                    "has_next": offset + limit < total_count,
                    "has_previous": page > 1
                }
            }
        except Exception as e:
            return {"error": f"Failed to get partners: {str(e)}"}
    
    def get_partners(self) -> Dict[str, Any]:
        """Get all partners from the configured Partner Manager environment."""
        try:
            # Return summary by default to avoid size limits
            return self.get_partners_summary()
        except Exception as e:
            return {"error": f"Failed to get partners: {str(e)}"}
    
    def get_partner_by_id(self, partner_id: str = "") -> Dict[str, Any]:
        """Get a specific partner by ID."""
        if not partner_id:
            return {"error": "Partner ID is required"}
        
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners/{partner_id}"
            result = api_call(endpoint)
            if "error" in result:
                return {"error": result["error"]}
            
            return {"success": True, "partner": result}
        except Exception as e:
            return {"error": f"Failed to get partner: {str(e)}"}
    
    def search_partners(self, search_term: str = "", limit: int = 50) -> Dict[str, Any]:
        """Search partners by name or other criteria with result limiting."""
        try:
            # Get partners summary first
            all_partners = self.get_partners_summary()
            if "error" in all_partners:
                return all_partners
            
            partners = all_partners.get("partners_summary", [])
            
            if search_term:
                # Simple search by name (case-insensitive)
                filtered_partners = [
                    partner for partner in partners
                    if search_term.lower() in partner.get("name", "").lower()
                ]
            else:
                filtered_partners = partners
            
            # Apply limit
            filtered_partners = filtered_partners[:limit]
            
            return {
                "success": True,
                "partners": filtered_partners,
                "count": len(filtered_partners),
                "search_term": search_term,
                "limit_applied": limit,
                "message": "Use get_partner_by_id to get full details for specific partners"
            }
        except Exception as e:
            return {"error": f"Failed to search partners: {str(e)}"}
    
    def save_partners_to_db(self, limit: int = 100) -> Dict[str, Any]:
        """Save partners data to a local database file for efficient querying."""
        try:
            import sqlite3
            
            # Create or connect to database
            db_path = "partners.db"
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Create table if not exists
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS partners (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    description TEXT,
                    partner_type TEXT,
                    status TEXT,
                    website_url TEXT,
                    created_date TEXT,
                    updated_date TEXT,
                    full_data TEXT
                )
            ''')
            
            # Get all partners from API
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners"
            result = api_call(endpoint)
            
            if "error" in result:
                return {"error": result["error"]}
            
            # Handle different response formats
            if isinstance(result, list):
                partners = result
            else:
                partners = result.get("partners", result.get("data", []))
            
            # Apply limit
            partners = partners[:limit]
            
            # Insert or update partners
            saved_count = 0
            for partner in partners:
                cursor.execute('''
                    INSERT OR REPLACE INTO partners 
                    (id, name, description, partner_type, status, website_url, created_date, updated_date, full_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    partner.get("id"),
                    partner.get("name"),
                    partner.get("description"),
                    partner.get("partnerType", partner.get("type")),
                    partner.get("status"),
                    partner.get("websiteUrl"),
                    partner.get("createdDate"),
                    partner.get("updatedDate"),
                    json.dumps(partner)
                ))
                saved_count += 1
            
            conn.commit()
            conn.close()
            
            return {
                "success": True,
                "message": f"Saved {saved_count} partners to database",
                "database_path": db_path,
                "partners_saved": saved_count
            }
            
        except Exception as e:
            return {"error": f"Failed to save partners to database: {str(e)}"}
    
    def get_partners_from_db(self, limit: int = 100) -> Dict[str, Any]:
        """Get partners from local database for efficient querying."""
        try:
            import sqlite3
            
            db_path = "partners.db"
            if not os.path.exists(db_path):
                return {"error": "Database not found. Run save_partners_to_db first."}
            
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Get partners from database
            cursor.execute('''
                SELECT id, name, description, partner_type, status, website_url, created_date, updated_date
                FROM partners
                ORDER BY name
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            
            partners = []
            for row in rows:
                partners.append({
                    "id": row[0],
                    "name": row[1],
                    "description": row[2],
                    "partner_type": row[3],
                    "status": row[4],
                    "website_url": row[5],
                    "created_date": row[6],
                    "updated_date": row[7]
                })
            
            # Get total count
            cursor.execute('SELECT COUNT(*) FROM partners')
            total_count = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                "success": True,
                "partners": partners,
                "count": len(partners),
                "total_in_db": total_count,
                "source": "database",
                "message": "Use get_partner_by_id to get full details for specific partners"
            }
            
        except Exception as e:
            return {"error": f"Failed to get partners from database: {str(e)}"}
    
    def create_partner(self, name: str, description: str = "", website_url: str = "", 
                      environment_id: str = "", host_flag: bool = False, 
                      partner_type: str = "Host") -> Dict[str, Any]:
        """Create a new partner in Anypoint Partner Manager."""
        if not name:
            return {"error": "Partner name is required"}
        
        try:
            # Build the partner data
            partner_data = {
                "name": name,
                "description": description,
                "websiteUrl": website_url,
                "environmentId": environment_id or ANYPOINT_ENV_ID,
                "hostFlag": host_flag,
                "partnerType": partner_type
            }
            
            # Remove empty values to avoid API issues
            partner_data = {k: v for k, v in partner_data.items() if v != ""}
            
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/partners"
            result = api_call(endpoint, method="POST", data=partner_data)
            
            if "error" in result:
                return {"error": result["error"]}
            
            return {
                "success": True,
                "partner": result,
                "message": f"Partner '{name}' created successfully"
            }
            
        except Exception as e:
            return {"error": f"Failed to create partner: {str(e)}"}

    def create_message_flow(self, name: str, direction: str, partnerFromId: str, partnerToId: str, configurations: list) -> Dict[str, Any]:
        """Create a message flow in Anypoint Partner Manager."""
        try:
            endpoint = f"/partnermanager/partners/api/v1/organizations/{ANYPOINT_ORG_ID}/environments/{ANYPOINT_ENV_ID}/documentflows"
            payload = {
                "name": name,
                "direction": direction,
                "partnerFromId": partnerFromId,
                "partnerToId": partnerToId,
                "configurations": configurations
            }
            result = api_call(endpoint, method="POST", data=payload)
            if "error" in result:
                return {"error": result["error"]}
            return {"success": True, "message_flow": result}
        except Exception as e:
            return {"error": f"Failed to create message flow: {str(e)}"}

# ── main server loop ──────────────────────────────────────────────────────────
def main():
    server = AnypointPartnerMCPServer()
    
    try:
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                
                line = line.strip()
                if not line:
                    continue
                
                request = json.loads(line)
                response = server.handle_request(request)
                
                # Only print response if it's not None (for notifications)
                if response is not None:
                    print(json.dumps(response), flush=True)
                    
            except json.JSONDecodeError as e:
                error_response = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32700, "message": f"Parse error: {str(e)}"},
                    "id": None
                }
                print(json.dumps(error_response), flush=True)
            except Exception as e:
                error_response = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32603, "message": f"Internal error: {str(e)}"},
                    "id": None
                }
                print(json.dumps(error_response), flush=True)
    except KeyboardInterrupt:
        pass
    except EOFError:
        pass

if __name__ == "__main__":
    main()