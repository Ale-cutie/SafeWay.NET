import React from 'react';
import { View, Text, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Logo, Card, C, s } from '../theme';
import { useApp } from '../app-context';
// 5 - Dashboard principal
const Tile = ({ icon, title, sub, onPress }) => (
  <Card onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 24 }}>
    <View style={{ width: 56, height: 56, borderRadius: 18, backgroundColor: C.dark, alignItems: 'center', justifyContent: 'center' }}><Ionicons name={icon} size={28} color="#fff" /></View>
    <View style={{ marginLeft: 16, flex: 1 }}><Text style={{ fontSize: 19, fontWeight: '800', color: C.dark }}>{title}</Text><Text style={s.muted}>{sub}</Text></View>
    <Ionicons name="chevron-forward" size={22} color={C.mid} />
  </Card>
);
export default function Dashboard({ navigation }) {
  const { user } = useApp();
  return (
    <Screen right={<TouchableOpacity onPress={() => navigation.navigate('Account')}><Ionicons name="person-circle" size={30} color={C.dark} /></TouchableOpacity>}>
      <View style={{ marginVertical: 24 }}><Logo size={32} /></View>
      <Text style={{ color: C.dark, fontWeight: '700', marginBottom: 8 }}>Salut, {user?.name || 'echipă'}</Text>
      <Tile icon="analytics" title="Predictions" sub="Riscuri de inundații, incendii, seisme" onPress={() => navigation.navigate('Predictions')} />
      <Tile icon="navigate" title="SafeWay GPS" sub="Cel mai sigur drum pentru echipaje" onPress={() => navigation.navigate('Gps')} />
      <Tile icon="chatbubbles" title="SafeWay AI" sub="Asistent pentru riscuri, rute și planuri (Pro)" onPress={() => navigation.navigate('Chat')} />
    </Screen>
  );
}