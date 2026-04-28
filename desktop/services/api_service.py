import httpx
from typing import Optional, Dict, Any
import json
from datetime import date
from config import API_BASE_URL


class ApiService:
    def __init__(self):
        self.base_url = API_BASE_URL
        self.token: Optional[str] = None
        self.user_info: Optional[Dict] = None
        self._client = httpx.Client(timeout=30.0)
        
    def set_token(self, token: str):
        self.token = token
        
    def clear_token(self):
        self.token = None
        self.user_info = None
        
    def _get_headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers
        
    def _handle_response(self, response: httpx.Response) -> Dict[str, Any]:
        if response.status_code == 401:
            return {"success": False, "error": "Unauthorized", "needs_login": True}
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", "Request failed")
            except:
                detail = f"Request failed with status {response.status_code}"
            return {"success": False, "error": detail}
        try:
            return response.json()
        except:
            return {"success": True, "data": response.text}
            
    def login(self, email: str, password: str) -> Dict[str, Any]:
        try:
            response = self._client.post(
                f"{self.base_url}/auth/login",
                json={"email": email, "password": password},
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                data = response.json()
                if "access_token" in data:
                    self.set_token(data["access_token"])
                    self._get_me()
                    return {"success": True, **data}
                return {"success": False, "error": "No access token in response"}
            elif response.status_code == 401:
                return {"success": False, "error": "Invalid email or password"}
            else:
                try:
                    detail = response.json().get("detail", "Login failed")
                except:
                    detail = f"Login failed with status {response.status_code}"
                return {"success": False, "error": detail}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def _get_me(self):
        try:
            response = self._client.get(
                f"{self.base_url}/auth/me",
                headers={"Authorization": f"Bearer {self.token}"} if self.token else {}
            )
            if response.status_code == 200:
                self.user_info = response.json()
        except:
            pass
            
    def is_admin(self) -> bool:
        return self.user_info.get("role") == "admin" if self.user_info else False
        
    def get_current_user(self) -> Optional[Dict]:
        return self.user_info
        
    def mark_attendance(self, user_id: str, confidence: float, status: str = "present") -> Dict[str, Any]:
        try:
            response = self._client.post(
                f"{self.base_url}/attendance/mark",
                json={
                    "user_id": user_id,
                    "confidence": confidence,
                    "status": status,
                    "marked_by": "desktop"
                },
                headers=self._get_headers()
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_today_attendance(self) -> Dict[str, Any]:
        try:
            response = self._client.get(
                f"{self.base_url}/attendance/today",
                headers=self._get_headers()
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_attendance(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        user_id: Optional[str] = None,
        status_filter: Optional[str] = None
    ) -> Dict[str, Any]:
        try:
            params = {}
            if start_date:
                params["date"] = start_date.isoformat()
            if user_id:
                params["user_id"] = user_id
            if status_filter:
                params["status"] = status_filter
            
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            
            response = self._client.get(
                f"{self.base_url}/attendance/",
                params=params,
                headers=headers
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_summary(self, summary_date: Optional[date] = None) -> Dict[str, Any]:
        try:
            params = {}
            if summary_date:
                params["summary_date"] = summary_date.isoformat()
            
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            
            response = self._client.get(
                f"{self.base_url}/attendance/summary",
                params=params,
                headers=headers
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_users(self, role: Optional[str] = None, search: Optional[str] = None) -> Dict[str, Any]:
        try:
            params = {}
            if role:
                params["role"] = role
            if search:
                params["search"] = search
                
            response = self._client.get(
                f"{self.base_url}/users/",
                params=params,
                headers=self._get_headers()
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_all_users(self) -> Dict[str, Any]:
        return self.get_users()
        
    def create_user(self, name: str, email: str, password: str, role: str = "student") -> Dict[str, Any]:
        try:
            response = self._client.post(
                f"{self.base_url}/users/",
                json={
                    "name": name,
                    "email": email,
                    "password": password,
                    "role": role
                },
                headers=self._get_headers()
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def upload_face_encoding(self, user_id: str, image_bytes: bytes) -> Dict[str, Any]:
        try:
            files = {"file": ("face.jpg", image_bytes, "image/jpeg")}
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            
            response = self._client.post(
                f"{self.base_url}/users/{user_id}/encode-face",
                files=files,
                headers=headers
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def upload_multiple_face_encodings(self, user_id: str, image_bytes_list: list) -> Dict[str, Any]:
        try:
            files = [
                ("files", (f"face_{i}.jpg", img_bytes, "image/jpeg"))
                for i, img_bytes in enumerate(image_bytes_list)
            ]
            headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
            
            response = self._client.post(
                f"{self.base_url}/users/{user_id}/encode-face-multiple",
                files=files,
                headers=headers
            )
            
            if response.status_code >= 400:
                return {"success": False, "error": response.text}
            return response.json()
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def get_encodings(self) -> Dict[str, Any]:
        try:
            response = self._client.get(
                f"{self.base_url}/users/",
                headers=self._get_headers()
            )
            
            response2 = self._client.get(
                "http://localhost:8000/api/users/",
                headers=self._get_headers()
            )
            
            if response2.status_code == 200:
                data = response2.json()
                encodings_data = []
                for user in data.get("data", []):
                    encodings_data.append({
                        "user_id": user["id"],
                        "name": user["name"]
                    })
                return {"success": True, "data": encodings_data}
            return {"success": False, "error": "Failed to get users"}
        except Exception as e:
            return {"success": False, "error": str(e)}
            
    def export_csv(self, start_date: date, end_date: date) -> Dict[str, Any]:
        try:
            response = self._client.get(
                f"{self.base_url}/attendance/export",
                params={
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat()
                },
                headers=self._get_headers()
            )
            return self._handle_response(response)
        except Exception as e:
            return {"success": False, "error": str(e)}
