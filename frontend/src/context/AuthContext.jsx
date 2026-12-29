import { useState } from "react";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    const email = localStorage.getItem("email");
    const mustChangePassword = localStorage.getItem("must_change_password") === "true";
    return token ? { token, role, email, mustChangePassword } : null;
  });

  const login = (data) => {
    localStorage.setItem("token", data.token);
    localStorage.setItem("role", data.role);
    localStorage.setItem("email", data.email || "");
    localStorage.setItem("must_change_password", String(!!data.must_change_password));
    setUser({
      token: data.token,
      role: data.role,
      email: data.email,
      mustChangePassword: !!data.must_change_password,
    });
  };

  const clearMustChange = () => {
    localStorage.setItem("must_change_password", "false");
    setUser((u) => (u ? { ...u, mustChangePassword: false } : u));
  };

  const logout = () => {
    ["token","role","email","must_change_password"].forEach(key => localStorage.removeItem(key));
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, clearMustChange }}>
      {children}
    </AuthContext.Provider>
  );
}

