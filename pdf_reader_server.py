import os, functools
import json
import sys
from typing import Dict, Any, List, Optional
import PyPDF2
import io

# ── PDF Reader MCP Server ────────────────────────────────────────────────────
class PDFReaderMCPServer:
    def __init__(self):
        self.tools = {
            "read_pdf": self.read_pdf,
            "extract_text": self.extract_text,
            "get_pdf_info": self.get_pdf_info,
            "convert_to_json": self.convert_to_json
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
    
    def handle_initialize(self, request_id: Any, params: Dict) -> Dict[str, Any]:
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
                    "name": "pdf-reader-mcp-server",
                    "version": "1.0.0"
                }
            }
        }
    
    def handle_list_tools(self, request_id: Any) -> Dict[str, Any]:
        """Handle tools/list request."""
        tools = []
        for name, func in self.tools.items():
            # Get function signature for better parameter definition
            if name == "read_pdf":
                schema = {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path to any PDF file (can be relative or absolute path)"}
                    },
                    "required": ["file_path"]
                }
            elif name == "extract_text":
                schema = {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path to any PDF file (can be relative or absolute path)"},
                        "page_number": {"type": "integer", "description": "Specific page number to extract (optional)"}
                    },
                    "required": ["file_path"]
                }
            elif name == "get_pdf_info":
                schema = {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path to any PDF file (can be relative or absolute path)"}
                    },
                    "required": ["file_path"]
                }
            elif name == "convert_to_json":
                schema = {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Path to any PDF file (can be relative or absolute path)"},
                        "include_metadata": {"type": "boolean", "description": "Include PDF metadata in output"},
                        "structured_output": {"type": "boolean", "description": "Try to structure the output as JSON"}
                    },
                    "required": ["file_path"]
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
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": f"Tool execution failed: {str(e)}"},
                "id": request_id
            }
    
    # ── TOOLS ─────────────────────────────────────────────────────────────────
    def read_pdf(self, file_path: str) -> Dict[str, Any]:
        """Read a PDF file and extract all text content. Accepts any PDF file path from user input."""
        try:
            # Handle relative and absolute paths
            if not os.path.isabs(file_path):
                # If it's a relative path, try to find it in common locations
                possible_paths = [
                    file_path,
                    os.path.join(os.getcwd(), file_path),
                    os.path.join("D:/DS/MCP-SelfOnboarding/", file_path)
                ]
                
                for path in possible_paths:
                    if os.path.exists(path):
                        file_path = path
                        break
                else:
                    return {"error": f"PDF file not found: {file_path}. Please provide the full path or ensure the file exists in the current directory."}
            
            if not os.path.exists(file_path):
                return {"error": f"PDF file not found: {file_path}"}
            
            # Validate it's actually a PDF file
            if not file_path.lower().endswith('.pdf'):
                return {"error": f"File is not a PDF: {file_path}"}
            
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                text_content = []
                for page_num, page in enumerate(pdf_reader.pages):
                    text = page.extract_text()
                    text_content.append({
                        "page": page_num + 1,
                        "text": text.strip()
                    })
                
                return {
                    "success": True,
                    "file_path": file_path,
                    "total_pages": len(pdf_reader.pages),
                    "content": text_content,
                    "file_size": os.path.getsize(file_path)
                }
                
        except Exception as e:
            return {"error": f"Failed to read PDF: {str(e)}"}
    
    def extract_text(self, file_path: str, page_number: Optional[int] = None) -> Dict[str, Any]:
        """Extract text from a specific page or all pages of a PDF. Accepts any PDF file path from user input."""
        try:
            # Handle relative and absolute paths
            if not os.path.isabs(file_path):
                possible_paths = [
                    file_path,
                    os.path.join(os.getcwd(), file_path),
                    os.path.join("D:/DS/MCP-SelfOnboarding/", file_path)
                ]
                
                for path in possible_paths:
                    if os.path.exists(path):
                        file_path = path
                        break
                else:
                    return {"error": f"PDF file not found: {file_path}. Please provide the full path or ensure the file exists in the current directory."}
            
            if not os.path.exists(file_path):
                return {"error": f"PDF file not found: {file_path}"}
            
            # Validate it's actually a PDF file
            if not file_path.lower().endswith('.pdf'):
                return {"error": f"File is not a PDF: {file_path}"}
            
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                if page_number is not None:
                    if page_number < 1 or page_number > len(pdf_reader.pages):
                        return {"error": f"Page number {page_number} is out of range (1-{len(pdf_reader.pages)})"}
                    
                    page = pdf_reader.pages[page_number - 1]
                    text = page.extract_text()
                    
                    return {
                        "success": True,
                        "file_path": file_path,
                        "page_number": page_number,
                        "text": text.strip()
                    }
                else:
                    # Extract all pages
                    all_text = ""
                    for page in pdf_reader.pages:
                        all_text += page.extract_text() + "\n"
                    
                    return {
                        "success": True,
                        "file_path": file_path,
                        "total_pages": len(pdf_reader.pages),
                        "text": all_text.strip()
                    }
                    
        except Exception as e:
            return {"error": f"Failed to extract text: {str(e)}"}
    
    def get_pdf_info(self, file_path: str) -> Dict[str, Any]:
        """Get metadata and information about a PDF file. Accepts any PDF file path from user input."""
        try:
            # Handle relative and absolute paths
            if not os.path.isabs(file_path):
                possible_paths = [
                    file_path,
                    os.path.join(os.getcwd(), file_path),
                    os.path.join("D:/DS/MCP-SelfOnboarding/", file_path)
                ]
                
                for path in possible_paths:
                    if os.path.exists(path):
                        file_path = path
                        break
                else:
                    return {"error": f"PDF file not found: {file_path}. Please provide the full path or ensure the file exists in the current directory."}
            
            if not os.path.exists(file_path):
                return {"error": f"PDF file not found: {file_path}"}
            
            # Validate it's actually a PDF file
            if not file_path.lower().endswith('.pdf'):
                return {"error": f"File is not a PDF: {file_path}"}
            
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                # Get basic info
                info = {
                    "file_path": file_path,
                    "total_pages": len(pdf_reader.pages),
                    "file_size": os.path.getsize(file_path)
                }
                
                # Get metadata if available
                if pdf_reader.metadata:
                    info["metadata"] = {
                        "title": pdf_reader.metadata.get("/Title", ""),
                        "author": pdf_reader.metadata.get("/Author", ""),
                        "subject": pdf_reader.metadata.get("/Subject", ""),
                        "creator": pdf_reader.metadata.get("/Creator", ""),
                        "producer": pdf_reader.metadata.get("/Producer", ""),
                        "creation_date": pdf_reader.metadata.get("/CreationDate", ""),
                        "modification_date": pdf_reader.metadata.get("/ModDate", "")
                    }
                
                return {
                    "success": True,
                    "info": info
                }
                
        except Exception as e:
            return {"error": f"Failed to get PDF info: {str(e)}"}
    
    def convert_to_json(self, file_path: str, include_metadata: bool = True, 
                       structured_output: bool = False) -> Dict[str, Any]:
        """Convert PDF content to JSON format, optionally trying to structure the output. Accepts any PDF file path from user input."""
        try:
            # Handle relative and absolute paths
            if not os.path.isabs(file_path):
                possible_paths = [
                    file_path,
                    os.path.join(os.getcwd(), file_path),
                    os.path.join("D:/DS/MCP-SelfOnboarding/", file_path)
                ]
                
                for path in possible_paths:
                    if os.path.exists(path):
                        file_path = path
                        break
                else:
                    return {"error": f"PDF file not found: {file_path}. Please provide the full path or ensure the file exists in the current directory."}
            
            if not os.path.exists(file_path):
                return {"error": f"PDF file not found: {file_path}"}
            
            # Validate it's actually a PDF file
            if not file_path.lower().endswith('.pdf'):
                return {"error": f"File is not a PDF: {file_path}"}
            
            # Read the PDF
            pdf_result = self.read_pdf(file_path)
            if "error" in pdf_result:
                return pdf_result
            
            # Get metadata if requested
            metadata = {}
            if include_metadata:
                info_result = self.get_pdf_info(file_path)
                if "success" in info_result:
                    metadata = info_result["info"]
            
            # Create JSON structure
            json_output = {
                "file_path": file_path,
                "extraction_timestamp": str(pdf_result.get("timestamp", "")),
                "total_pages": pdf_result["total_pages"],
                "content": pdf_result["content"]
            }
            
            if metadata:
                json_output["metadata"] = metadata
            
            # Try to structure the content if requested
            if structured_output:
                json_output["structured_content"] = self._try_structure_content(pdf_result["content"])
            
            return {
                "success": True,
                "json_data": json_output,
                "message": f"Successfully converted PDF to JSON format"
            }
            
        except Exception as e:
            return {"error": f"Failed to convert PDF to JSON: {str(e)}"}
    
    def _try_structure_content(self, content: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Try to structure the PDF content into a more organized format."""
        structured = {
            "sections": [],
            "key_information": {},
            "tables": [],
            "lists": []
        }
        
        # Combine all text
        full_text = ""
        for page in content:
            full_text += page["text"] + "\n"
        
        # Try to identify sections (headers, etc.)
        lines = full_text.split('\n')
        current_section = ""
        
        for line in lines:
            line = line.strip()
            if line:
                # Simple heuristic: lines in all caps might be headers
                if line.isupper() and len(line) > 3:
                    current_section = line
                    structured["sections"].append({
                        "title": line,
                        "content": []
                    })
                elif current_section and structured["sections"]:
                    structured["sections"][-1]["content"].append(line)
        
        return structured

# ── main server loop ──────────────────────────────────────────────────────────
def main():
    server = PDFReaderMCPServer()
    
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