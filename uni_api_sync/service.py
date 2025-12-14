"""服务管理模块"""

import subprocess
import time

import httpx


def restart_service(command: str) -> tuple[bool, str]:
    """重启服务"""
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            return True, result.stdout
        else:
            return False, result.stderr or result.stdout
    except subprocess.TimeoutExpired:
        return False, "Command timed out"
    except Exception as e:
        return False, str(e)


def health_check(url: str, api_key: str = "", timeout: int = 30, retries: int = 3, retry_delay: int = 5) -> tuple[bool, str]:
    """健康检查"""
    headers = {}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'
    
    last_error = ""
    
    for attempt in range(retries):
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.get(url, headers=headers)
                if response.status_code == 200:
                    data = response.json()
                    if 'data' in data or 'object' in data:
                        return True, f"Health check passed (attempt {attempt + 1})"
                    else:
                        last_error = "Invalid response format"
                else:
                    last_error = f"HTTP {response.status_code}"
        except httpx.TimeoutException:
            last_error = "Request timed out"
        except httpx.RequestError as e:
            last_error = f"Request error: {e}"
        except Exception as e:
            last_error = str(e)
        
        if attempt < retries - 1:
            time.sleep(retry_delay)
    
    return False, f"Health check failed after {retries} attempts: {last_error}"


def wait_for_service_ready(url: str, api_key: str = "", max_wait: int = 60, check_interval: int = 5) -> tuple[bool, str]:
    """等待服务就绪"""
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        is_healthy, msg = health_check(url, api_key, timeout=10, retries=1)
        if is_healthy:
            elapsed = time.time() - start_time
            return True, f"Service ready after {elapsed:.1f}s"
        time.sleep(check_interval)
    
    return False, f"Service not ready after {max_wait}s"
