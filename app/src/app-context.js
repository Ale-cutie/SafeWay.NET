import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useRef,
} from 'react';

import { onAuthStateChanged } from 'firebase/auth';

import { auth } from './firebase';

import {
  registerUser,
  loginUser,
  logoutUser,
} from './auth-service';

const A = createContext();

export const useApp = () => useContext(A);

export const AppProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const [newAccount, setNewAccount] = useState(false);

  const [plan, setPlan] = useState(null);

  const [pos, setPos] = useState({
    lat: 45.75,
    lon: 21.23,
  });

  const [route, setRoute] = useState(null);

  const [destination, setDestination] = useState(null);

  const authOperation = useRef(false);


  const clearRoute = () => {
    setRoute(null);
    setDestination(null);
  };


  const formatUser = (firebaseUser) => {
    if (!firebaseUser) {
      return null;
    }

    return {
      uid: firebaseUser.uid,
      name:
        firebaseUser.displayName ||
        firebaseUser.email ||
        'Utilizator',
      email: firebaseUser.email,
      emailVerified: firebaseUser.emailVerified,
    };
  };


  // Restore the Firebase session when the app starts
  useEffect(() => {
    const unsubscribe = onAuthStateChanged(
      auth,
      (firebaseUser) => {
        if (authOperation.current) {
          return;
        }

        setUser(formatUser(firebaseUser));

        if (!firebaseUser) {
          setPlan(null);
          setNewAccount(false);
          setRoute(null);
          setDestination(null);
        }

        setAuthLoading(false);
      },
      (error) => {
        console.error('Firebase authentication error:', error);
        setUser(null);
        setAuthLoading(false);
      }
    );

    return unsubscribe;
  }, []);


  // Register
  const register = async (name, email, password) => {
    authOperation.current = true;

    try {
      const firebaseUser = await registerUser(
        name,
        email,
        password
      );

      setNewAccount(true);
      setUser(formatUser(firebaseUser));

      return firebaseUser;

    } catch (error) {
      // Account creation and Firestore writes are separate operations.
      // If profile creation fails, close the session and allow login retry.
      if (auth.currentUser) {
        try {
          await logoutUser();
        } catch (logoutError) {
          console.error(logoutError);
        }
      }

      setUser(formatUser(auth.currentUser));

      throw error;

    } finally {
      authOperation.current = false;
      setAuthLoading(false);
    }
  };


  // Login
  const login = async (email, password) => {
    authOperation.current = true;

    try {
      const firebaseUser = await loginUser(
        email,
        password
      );

      setNewAccount(false);
      setUser(formatUser(firebaseUser));

      return firebaseUser;

    } catch (error) {
      if (auth.currentUser) {
        try {
          await logoutUser();
        } catch (logoutError) {
          console.error(logoutError);
        }
      }

      setUser(formatUser(auth.currentUser));

      throw error;

    } finally {
      authOperation.current = false;
      setAuthLoading(false);
    }
  };


  // Logout
  const signOut = async () => {
    await logoutUser();

    setUser(null);
    setPlan(null);
    setNewAccount(false);

    clearRoute();

    setPos({
      lat: 45.75,
      lon: 21.23,
    });
  };


  return (
    <A.Provider
      value={{
        user,
        authLoading,
        newAccount,

        register,
        login,
        signOut,

        plan,
        setPlan,

        pos,
        setPos,

        route,
        setRoute,

        destination,
        setDestination,

        clearRoute,
      }}
    >
      {children}
    </A.Provider>
  );
};