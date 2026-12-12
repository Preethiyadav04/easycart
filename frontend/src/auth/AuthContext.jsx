import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { attachAccessToken, clearAccessToken } from '../api/client.js';
import {
  bootstrapCsrf,
  getCurrentUser,
  refreshAccessToken,
} from '../api/auth.js';
import {
  clearAccessToken as clearStoredAccessToken,
  setAccessToken as setStoredAccessToken,
} from './authStorage.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessTokenState] = useState(null);
  const [isInitializing, setIsInitializing] = useState(true);
  const actionVersionRef = useRef(0);
  const restorationStartedRef = useRef(false);

  const clearAuthenticationData = useCallback(() => {
    actionVersionRef.current += 1;
    clearStoredAccessToken();
    clearAccessToken();
    setAccessTokenState(null);
    setUser(null);
    setIsInitializing(false);
  }, []);

  const setAuthenticationData = useCallback((nextAccessToken, userProfile) => {
    actionVersionRef.current += 1;
    if (!nextAccessToken) {
      clearStoredAccessToken();
      clearAccessToken();
      setAccessTokenState(null);
      setUser(null);
      setIsInitializing(false);
      return;
    }

    setStoredAccessToken(nextAccessToken);
    attachAccessToken(nextAccessToken);
    setAccessTokenState(nextAccessToken);
    setUser(userProfile);
    setIsInitializing(false);
  }, []);

  useEffect(() => {
    if (restorationStartedRef.current) {
      return;
    }
    restorationStartedRef.current = true;

    const restorationVersion = actionVersionRef.current;

    const restoreSession = async () => {
      try {
        await bootstrapCsrf();
        const refreshResult = await refreshAccessToken();
        const restoredAccessToken = refreshResult?.access;

        if (
          typeof restoredAccessToken !== 'string'
          || !restoredAccessToken.trim()
          || actionVersionRef.current !== restorationVersion
        ) {
          if (actionVersionRef.current === restorationVersion) {
            clearAuthenticationData();
          }
          return;
        }

        setStoredAccessToken(restoredAccessToken);
        attachAccessToken(restoredAccessToken);

        const restoredUser = await getCurrentUser(restoredAccessToken);
        if (actionVersionRef.current !== restorationVersion) {
          return;
        }
        if (!restoredUser || typeof restoredUser !== 'object' || Array.isArray(restoredUser)) {
          clearAuthenticationData();
          return;
        }

        setAccessTokenState(restoredAccessToken);
        setUser(restoredUser);
      } catch {
        if (actionVersionRef.current === restorationVersion) {
          clearAuthenticationData();
        }
      } finally {
        if (actionVersionRef.current === restorationVersion) {
          setIsInitializing(false);
        }
      }
    };

    restoreSession();
  }, [clearAuthenticationData]);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(accessToken),
      isInitializing,
      setAuthenticationData,
      clearAuthenticationData,
    }),
    [accessToken, user, isInitializing, setAuthenticationData, clearAuthenticationData],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }

  return context;
}
