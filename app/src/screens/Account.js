import React, { useState } from 'react';

import {
  View,
  Text,
  Alert,
  ActivityIndicator,
} from 'react-native';

import { Ionicons } from '@expo/vector-icons';

import {
  Screen,
  Btn,
  Card,
  C,
  s,
} from '../theme';

import { useApp } from '../app-context';


export default function Account({ navigation }) {
  const { user, plan, signOut } = useApp();

  const [loading, setLoading] = useState(false);


  const handleLogout = async () => {
    if (loading) return;

    setLoading(true);

    try {
      await signOut();

      // App.js automatically redirects to Home.

    } catch (error) {
      Alert.alert(
        'Eroare',
        'Nu s-a putut realiza delogarea.'
      );

    } finally {
      setLoading(false);
    }
  };


  const Row = ({ k, v }) => (
    <View style={{ paddingVertical: 10 }}>
      <Text style={s.muted}>{k}</Text>

      <Text
        style={{
          fontSize: 17,
          fontWeight: '700',
          color: C.dark,
        }}
      >
        {v}
      </Text>
    </View>
  );


  return (
    <Screen nav={navigation} title="Cont">

      <View
        style={{
          alignItems: 'center',
          marginVertical: 16,
        }}
      >
        <Ionicons
          name="person-circle"
          size={90}
          color={C.dark}
        />
      </View>

      <Card>
        <Row
          k="Nume / organizație"
          v={user?.name || '—'}
        />

        <Row
          k="Email"
          v={user?.email || '—'}
        />

        <Row
          k="Plan (demo)"
          v={plan ? plan.toUpperCase() : 'Basic'}
        />

        <Row
          k="Status cont"
          v="Autentificat"
        />
      </Card>

      <Btn
        title="Schimbă planul"
        icon="card"
        light
        onPress={() => navigation.navigate('Plans')}
      />

      <View style={{ flex: 1 }} />

      {loading ? (
        <ActivityIndicator
          size="large"
          color={C.dark}
        />
      ) : (
        <Btn
          title="Log out"
          icon="log-out"
          onPress={handleLogout}
          style={{ marginBottom: 16 }}
        />
      )}

    </Screen>
  );
}