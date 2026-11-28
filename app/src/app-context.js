import React, { createContext, useContext, useState } from 'react';

const A = createContext();

export const useApp = () => useContext(A);

export const AppProvider = ({ children }) => {
  const [user, setUser] = useState(null);             // { name }
  const [plan, setPlan] = useState(null);             // 'basic' | 'pro' | 'org'
  const [pos, setPos] = useState({ lat: 45.75, lon: 21.23 });
  const [route, setRoute] = useState(null);           // ruta curentă pe hartă
  const [destination, setDestination] = useState(null); // { name, lat, lon }

  const clearRoute = () => {
    setRoute(null);
    setDestination(null);
  };

  const signOut = () => {
    setUser(null);
    setPlan(null);
    clearRoute();
  };

  return (
    <A.Provider
      value={{
        user,
        setUser,
        plan,
        setPlan,
        pos,
        setPos,
        route,
        setRoute,
        destination,
        setDestination,
        clearRoute,
        signOut,
      }}
    >
      {children}
    </A.Provider>
  );
};
