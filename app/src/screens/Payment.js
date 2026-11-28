import React from 'react';
import { Text } from 'react-native';
import { Screen, Btn, Card, Field, s } from '../theme';
import { PLANS } from './Plans';
import { useApp } from '../app-context';
// 4 - Plată (demo; de integrat Stripe în mod test)
export default function Payment({ navigation, route }) {
  const { setPlan } = useApp(); const p = PLANS.find((x) => x.id === route.params.plan);
  const pay = () => { setPlan(p.id); navigation.reset({ index: 0, routes: [{ name: 'Dashboard' }] }); };
  return (
    <Screen nav={navigation} title="Plată">
      <Card style={{ marginTop: 16 }}>
        <Text style={s.label}>Plan {p.name} – {p.price}€/lună</Text>
        <Field placeholder="Nume pe card" />
        <Field placeholder="Număr card" keyboardType="numeric" />
        <Field placeholder="LL/AA" style={{ width: '45%' }} />
      </Card>
      <Btn title={`Plătește ${p.price}€`} icon="lock-closed" onPress={pay} />
      <Text style={[s.muted, { textAlign: 'center' }]}>Demo – nicio plată reală.</Text>
    </Screen>
  );
}
