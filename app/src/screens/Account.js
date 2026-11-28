import React from 'react';
import { View, Text } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Btn, Card, C, s } from '../theme';
import { useApp } from '../app-context';
// Pagina de cont
export default function Account({ navigation }) {
  const { user, plan, signOut } = useApp();
  const Row = ({ k, v }) => <View style={{ paddingVertical: 10 }}><Text style={s.muted}>{k}</Text><Text style={{ fontSize: 17, fontWeight: '700', color: C.dark }}>{v}</Text></View>;
  return (
    <Screen nav={navigation} title="Cont">
      <View style={{ alignItems: 'center', marginVertical: 16 }}><Ionicons name="person-circle" size={90} color={C.dark} /></View>
      <Card><Row k="Nume" v={user?.name || '—'} /><Row k="Plan" v={plan ? plan.toUpperCase() : 'Basic'} /></Card>
      <Btn title="Schimbă planul" icon="card" light onPress={() => navigation.navigate('Plans')} />
      <View style={{ flex: 1 }} />
      <Btn title="Log out" icon="log-out" onPress={() => { signOut(); navigation.reset({ index: 0, routes: [{ name: 'Home' }] }); }} style={{ marginBottom: 16 }} />
    </Screen>
  );
}
