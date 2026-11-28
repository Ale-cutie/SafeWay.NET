import React, { createContext, useContext, useState } from 'react';
const A = createContext();
export const useApp = () => useContext(A);
export const AppProvider = ({ children }) => {
  const [user, setUser] = useState(null);     // { name }
  const [plan, setPlan] = useState(null);     // 'basic' | 'pro' | 'org'
  const [pos, setPos] = useState({ lat: 45.75, lon: 21.23 });
  const [route, setRoute] = useState(null);   // ruta curentă pe hartă
  const signOut = () => { setUser(null); setPlan(null); setRoute(null); };
  return <A.Provider value={{ user, setUser, plan, setPlan, pos, setPos, route, setRoute, signOut }}>{children}</A.Provider>;
};
