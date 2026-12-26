import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import api from "../services/api";

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: string;
  photo_url?: string | null;
  phone?: string | null;
  alternate_phone?: string | null;
  city?: string | null;
  state?: string | null;
  country?: string | null;
  address?: string | null;
}

interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = async (): Promise<void> => {
    const response = await api.get<User>("/auth/me");
    setUser(response.data);
    localStorage.setItem("ioft_user", JSON.stringify(response.data));
  };

  // ==========================================================
  // 1. VALIDATE EXISTING SESSION
  // ==========================================================

  useEffect(() => {
    let isMounted = true;

    const validateSession = async () => {
      const token = localStorage.getItem("ioft_access_token");

      if (!token) {
        if (isMounted) setIsLoading(false);
        return;
      }

      try {
        // The backend is the source of truth for the current user.
        const response = await api.get<User>("/auth/me");

        if (!isMounted) return;

        setUser(response.data);
        localStorage.setItem("ioft_user", JSON.stringify(response.data));
      } catch {
        localStorage.removeItem("ioft_access_token");
        localStorage.removeItem("ioft_user");

        if (isMounted) {
          setUser(null);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    void validateSession();

    return () => {
      isMounted = false;
    };
  }, []);

  // ==========================================================
  // 2. USER LOGIN
  // ==========================================================

  const login = async (email: string, password: string): Promise<void> => {
    setIsLoading(true);

    try {
      const response = await api.post<LoginResponse>("/auth/login", {
        email: email.trim(),
        password,
      });

      const { access_token, user: loggedInUser } = response.data;

      if (!access_token || !loggedInUser) {
        throw new Error("The server returned an incomplete login response.");
      }

      localStorage.setItem("ioft_access_token", access_token);
      localStorage.setItem("ioft_user", JSON.stringify(loggedInUser));

      setUser(loggedInUser);
    } catch (error) {
      // Do not leave a previous/stale user authenticated after a failed login.
      localStorage.removeItem("ioft_access_token");
      localStorage.removeItem("ioft_user");
      setUser(null);
      throw error;
    } finally {
      setIsLoading(false);
    }
  };

  // ==========================================================
  // 3. USER LOGOUT
  // ==========================================================

  const logout = async (): Promise<void> => {
    try {
      // Ask the backend to revoke the current token.
      await api.post("/auth/logout");
    } catch (error) {
      // Local logout must still complete if the server is unavailable
      // or the token has already expired.
      console.error("Backend logout or token revocation failed:", error);
    } finally {
      localStorage.removeItem("ioft_access_token");
      localStorage.removeItem("ioft_user");
      setUser(null);
    }
  };

  // ==========================================================
  // 4. AUTHENTICATION CONTEXT
  // ==========================================================

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// ==========================================================
// 5. AUTHENTICATION HOOK
// ==========================================================

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}
