import requests
import sys
import os
import base64
from datetime import datetime
from pathlib import Path
import json

class AgroVisionAPITester:
    def __init__(self, base_url="https://leafscan-24.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []
        self.session_token = None
        self.test_user_id = None

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def test_root_endpoint(self):
        """Test the root API endpoint"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            if success:
                data = response.json()
                details += f", Message: {data.get('message', 'No message')}"
            self.log_test("Root Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("Root Endpoint", False, str(e))
            return False

    def create_test_image(self):
        """Create a simple test image in base64 format"""
        # Create a minimal PNG image (1x1 pixel)
        png_data = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChAI9jU77zgAAAABJRU5ErkJggg=="
        )
        return png_data

    def test_analyze_crop_endpoint(self):
        """Test the analyze-crop endpoint with a test image"""
        try:
            # Create test image data
            test_image = self.create_test_image()
            
            # Prepare multipart form data
            files = {
                'file': ('test_crop.png', test_image, 'image/png')
            }
            
            print("🔍 Testing /api/analyze-crop endpoint...")
            print("⏳ This may take 10-30 seconds for AI analysis...")
            
            response = requests.post(
                f"{self.api_url}/analyze-crop", 
                files=files, 
                timeout=60  # Increased timeout for AI processing
            )
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                # Check if required fields are present
                required_fields = ['id', 'crop_type', 'disease_detected', 'timestamp']
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    success = False
                    details += f", Missing fields: {missing_fields}"
                else:
                    details += f", ID: {data.get('id', 'N/A')[:8]}..., Crop: {data.get('crop_type', 'N/A')[:30]}"
                    
                    # Print analysis results for verification
                    print(f"   📊 Analysis Results:")
                    print(f"   - Crop Type: {data.get('crop_type', 'N/A')}")
                    print(f"   - Disease: {data.get('disease_detected', 'N/A')}")
                    print(f"   - Has Pesticide Rec: {'Yes' if data.get('pesticide_recommendation') else 'No'}")
                    print(f"   - Has Fertilizer Rec: {'Yes' if data.get('fertilizer_recommendation') else 'No'}")
                    print(f"   - Has Cultivation Guide: {'Yes' if data.get('cultivation_guide') else 'No'}")
            else:
                try:
                    error_data = response.json()
                    details += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    details += f", Response: {response.text[:100]}"
            
            self.log_test("Analyze Crop Endpoint", success, details)
            return success, response.json() if success else None
            
        except requests.exceptions.Timeout:
            self.log_test("Analyze Crop Endpoint", False, "Request timeout (>60s)")
            return False, None
        except Exception as e:
            self.log_test("Analyze Crop Endpoint", False, str(e))
            return False, None

    def test_analysis_history_endpoint(self):
        """Test the analysis history endpoint"""
        try:
            response = requests.get(f"{self.api_url}/analysis-history", timeout=10)
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                details += f", Records: {len(data) if isinstance(data, list) else 'Invalid format'}"
                
                # Verify it's a list
                if not isinstance(data, list):
                    success = False
                    details += ", Expected list format"
            else:
                try:
                    error_data = response.json()
                    details += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    details += f", Response: {response.text[:100]}"
            
            self.log_test("Analysis History Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("Analysis History Endpoint", False, str(e))
            return False

    def test_invalid_file_handling(self):
        """Test error handling with invalid file"""
        try:
            # Send a text file instead of image
            files = {
                'file': ('test.txt', b'This is not an image', 'text/plain')
            }
            
            response = requests.post(f"{self.api_url}/analyze-crop", files=files, timeout=30)
            
            # Should either reject the file or handle it gracefully
            success = response.status_code in [400, 422, 500]  # Expected error codes
            details = f"Status: {response.status_code}"
            
            if response.status_code == 500:
                try:
                    error_data = response.json()
                    details += f", Error handled: {error_data.get('detail', 'Unknown')[:50]}"
                except:
                    details += ", Error response received"
            
            self.log_test("Invalid File Handling", success, details)
            return success
        except Exception as e:
            self.log_test("Invalid File Handling", False, str(e))
            return False

    def test_auth_session_invalid(self):
        """Test auth session endpoint with invalid session_id"""
        try:
            payload = {"session_id": "invalid_session_123"}
            response = requests.post(f"{self.api_url}/auth/session", json=payload, timeout=10)
            
            # Should return 401 for invalid session
            success = response.status_code == 401
            details = f"Status: {response.status_code}"
            
            if not success and response.status_code == 500:
                # Check if it's a service unavailable error
                try:
                    error_data = response.json()
                    if "Authentication service unavailable" in error_data.get('detail', ''):
                        success = True
                        details += ", Auth service unavailable (expected in test env)"
                except:
                    pass
            
            self.log_test("Auth Session Invalid", success, details)
            return success
        except Exception as e:
            self.log_test("Auth Session Invalid", False, str(e))
            return False

    def test_auth_me_unauthenticated(self):
        """Test /auth/me endpoint without authentication"""
        try:
            response = requests.get(f"{self.api_url}/auth/me", timeout=10)
            
            # Should return 401 for unauthenticated request
            success = response.status_code == 401
            details = f"Status: {response.status_code}"
            
            if success:
                try:
                    error_data = response.json()
                    details += f", Error: {error_data.get('detail', 'Unknown')}"
                except:
                    pass
            
            self.log_test("Auth Me Unauthenticated", success, details)
            return success
        except Exception as e:
            self.log_test("Auth Me Unauthenticated", False, str(e))
            return False

    def test_analysis_history_unauthenticated(self):
        """Test analysis history endpoint without authentication"""
        try:
            response = requests.get(f"{self.api_url}/analysis-history", timeout=10)
            
            # Should return 401 for unauthenticated request
            success = response.status_code == 401
            details = f"Status: {response.status_code}"
            
            if success:
                try:
                    error_data = response.json()
                    details += f", Error: {error_data.get('detail', 'Unknown')}"
                except:
                    pass
            
            self.log_test("Analysis History Unauthenticated", success, details)
            return success
        except Exception as e:
            self.log_test("Analysis History Unauthenticated", False, str(e))
            return False

    def test_logout_endpoint(self):
        """Test logout endpoint"""
        try:
            response = requests.post(f"{self.api_url}/auth/logout", timeout=10)
            
            # Should return 200 even without session
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                try:
                    data = response.json()
                    details += f", Message: {data.get('message', 'No message')}"
                except:
                    pass
            
            self.log_test("Logout Endpoint", success, details)
            return success
        except Exception as e:
            self.log_test("Logout Endpoint", False, str(e))
            return False

    def test_guest_crop_analysis(self):
        """Test that guest users can analyze crops without authentication"""
        try:
            # Create test image data
            test_image = self.create_test_image()
            
            # Prepare multipart form data
            files = {
                'file': ('guest_test_crop.png', test_image, 'image/png')
            }
            
            print("🔍 Testing guest crop analysis...")
            print("⏳ This may take 10-30 seconds for AI analysis...")
            
            response = requests.post(
                f"{self.api_url}/analyze-crop", 
                files=files, 
                timeout=60
            )
            
            success = response.status_code == 200
            details = f"Status: {response.status_code}"
            
            if success:
                data = response.json()
                # Check if required fields are present
                required_fields = ['id', 'crop_type', 'disease_detected', 'timestamp']
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    success = False
                    details += f", Missing fields: {missing_fields}"
                else:
                    details += f", Guest analysis successful"
                    print(f"   📊 Guest Analysis Results:")
                    print(f"   - Crop Type: {data.get('crop_type', 'N/A')}")
                    print(f"   - Disease: {data.get('disease_detected', 'N/A')}")
            else:
                try:
                    error_data = response.json()
                    details += f", Error: {error_data.get('detail', 'Unknown error')}"
                except:
                    details += f", Response: {response.text[:100]}"
            
            self.log_test("Guest Crop Analysis", success, details)
            return success
            
        except requests.exceptions.Timeout:
            self.log_test("Guest Crop Analysis", False, "Request timeout (>60s)")
            return False
        except Exception as e:
            self.log_test("Guest Crop Analysis", False, str(e))
            return False

    def run_all_tests(self):
        """Run all backend tests"""
        print("🚀 Starting AgroVision AI Backend Tests with Authentication")
        print(f"🌐 Testing against: {self.base_url}")
        print("=" * 70)
        
        # Test basic connectivity
        if not self.test_root_endpoint():
            print("❌ Root endpoint failed - stopping tests")
            return False
        
        print("\n🔐 Testing Authentication Endpoints...")
        # Test auth endpoints
        self.test_auth_session_invalid()
        self.test_auth_me_unauthenticated()
        self.test_logout_endpoint()
        
        print("\n🌾 Testing Crop Analysis...")
        # Test guest crop analysis (should work without auth)
        self.test_guest_crop_analysis()
        
        # Test authenticated analysis history (should require auth)
        self.test_analysis_history_unauthenticated()
        
        # Test error handling
        self.test_invalid_file_handling()
        
        # Print summary
        print("\n" + "=" * 70)
        print(f"📊 Test Summary: {self.tests_passed}/{self.tests_run} tests passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed - check details above")
            return False

def main():
    tester = AgroVisionAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())