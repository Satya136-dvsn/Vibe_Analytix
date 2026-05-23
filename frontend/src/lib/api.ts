// src/lib/api.ts

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

// Auth token management - modular for future cookie migration
export const authService = {
  getToken: (): string | null => {
    if (typeof window === "undefined") return null;
    return localStorage.getItem("vibe_token");
  },
  setToken: (token: string): void => {
    if (typeof window === "undefined") return;
    localStorage.setItem("vibe_token", token);
  },
  removeToken: (): void => {
    if (typeof window === "undefined") return;
    localStorage.removeItem("vibe_token");
  },
  isAuthenticated: (): boolean => {
    return !!authService.getToken();
  }
};

interface RequestOptions extends RequestInit {
  requiresAuth?: boolean;
}

export async function fetchApi<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { requiresAuth = true, ...customConfig } = options;
  
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...((customConfig.headers as Record<string, string>) || {}),
  };

  if (requiresAuth) {
    const token = authService.getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    } else {
      // In a more robust system, we might redirect to login here
      console.warn(`Request to ${endpoint} requires auth but no token found.`);
    }
  }

  // Remove Content-Type if it's FormData (browser sets it automatically with boundary)
  if (customConfig.body instanceof FormData) {
    delete headers["Content-Type"];
  }

  const config: RequestInit = {
    ...customConfig,
    headers,
  };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, config);

  if (!response.ok) {
    let errorMsg = "An error occurred";
    try {
      const errorData = await response.json();
      errorMsg = errorData.message || errorData.detail || errorMsg;
    } catch (e) {
      // Not JSON
      errorMsg = response.statusText;
    }
    const error = new Error(errorMsg) as Error & { status?: number };
    error.status = response.status;
    throw error;
  }

  return response.json();
}
