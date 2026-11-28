import React, { useState } from 'react';
import { View, Text, ScrollView, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Btn, Card, C } from '../theme';
import { useApp } from '../app-context';
export const PLANS = [
  { id: 'basic', name: 'Basic', price: 0, who: 'ONG-uri mici și voluntari', feats: ['Hartă + rută sigură', 'Alerte de risc', '1 echipă'] },
  { id: 'pro', name: 'Pro', price: 99, who: 'Firme de logistică, utilități', feats: ['Predicții de dezastre', 'Până la 10 echipe', 'Descărcare date'] },
  { id: 'org', name: 'Organizație', price: 299, who: 'Organizații mari, asigurători', feats: ['Echipe nelimitate', 'Acces API', 'Suport prioritar'] },
];
// 3 - Alege planul (doar după Sign up)
export default function Plans({ navigation }) {
  const { plan } = useApp(); const [sel, setSel] = useState(plan || 'pro');
  const next = () => navigation.navigate(sel === 'basic' ? 'Dashboard' : 'Payment', { plan: sel });
  return (
    <Screen nav={navigation} title="Alege un plan">
      <ScrollView showsVerticalScrollIndicator={false}>
        {PLANS.map((p) => (
          <Card key={p.id} onPress={() => setSel(p.id)} style={sel === p.id ? { borderWidth: 3, borderColor: C.dark } : {}}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <Text style={{ fontSize: 20, fontWeight: '800', color: C.dark }}>{p.name}</Text>
              <Text style={{ fontSize: 20, fontWeight: '800', color: C.mid }}>{p.price ? `${p.price}€/lună` : 'Gratuit'}</Text>
            </View>
            <Text style={{ color: '#5B7686', marginBottom: 8 }}>{p.who}</Text>
            {p.feats.map((f) => <View key={f} style={{ flexDirection: 'row', marginTop: 4 }}><Ionicons name="checkmark-circle" size={18} color={C.ok} /><Text style={{ marginLeft: 8, color: C.text }}>{f}</Text></View>)}
          </Card>
        ))}
      </ScrollView>
      <Btn title="Alege planul" onPress={next} />
    </Screen>
  );
}
