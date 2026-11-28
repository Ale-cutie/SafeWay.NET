import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView, ActivityIndicator, Share, Alert } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Btn, Card, C } from '../theme';
import { getPredictions } from '../api';
import { useApp } from '../app-context';
// Baza de date de predicții + Download
const ICON = { flood: 'water', wildfire: 'flame', earthquake: 'pulse' };
export default function Predictions({ navigation }) {
  const [data, setData] = useState(null); const { plan } = useApp();
  useEffect(() => { getPredictions().then(setData); }, []);
  const download = () => {
    if (plan === 'basic' || !plan) return Alert.alert('Plan Pro necesar', 'Descărcarea datelor este disponibilă în planurile Pro și Organizație.');
    const csv = 'tip,risc,lat,lon,detalii\n' + data.map((d) => `${d.type},${d.risk},${d.lat},${d.lon},"${d.label}"`).join('\n');
    Share.share({ message: csv, title: 'predictii.csv' });
  };
  return (
    <Screen nav={navigation} title="Baza de predicții">
      {!data ? <ActivityIndicator style={{ marginTop: 60 }} color={C.dark} /> : (
        <ScrollView showsVerticalScrollIndicator={false}>
          {data.map((d) => {
            const col = d.risk > 0.66 ? C.danger : d.risk > 0.33 ? '#E0A100' : C.ok;
            return (
              <Card key={d.id}>
                <View style={{ flexDirection: 'row', alignItems: 'center' }}>
                  <Ionicons name={ICON[d.type] || 'alert-circle'} size={26} color={C.dark} />
                  <Text style={{ flex: 1, marginLeft: 12, fontWeight: '700', color: C.dark, textTransform: 'capitalize' }}>{d.type}</Text>
                  <Text style={{ fontWeight: '800', color: col }}>{Math.round(d.risk * 100)}%</Text>
                </View>
                <View style={{ height: 8, backgroundColor: C.light, borderRadius: 4, marginVertical: 10 }}><View style={{ width: `${d.risk * 100}%`, height: 8, borderRadius: 4, backgroundColor: col }} /></View>
                <Text style={{ color: '#5B7686' }}>{d.label}</Text>
              </Card>
            );
          })}
        </ScrollView>
      )}
      <Btn title="Download" icon="download" onPress={download} />
    </Screen>
  );
}
