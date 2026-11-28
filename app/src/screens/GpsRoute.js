import React, { useEffect, useState } from 'react';
import { View, Text, FlatList, TouchableOpacity, ActivityIndicator } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Field, C } from '../theme';
import { geocode, getHazards, safeRoute } from '../api';
import { useApp } from '../app-context';
// Pagina de căutare destinație + alegere rută (tastatura apare automat)
export default function GpsRoute({ navigation }) {
  const { pos, setRoute } = useApp(); const [q, setQ] = useState(''); const [res, setRes] = useState([]); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const [haz, setHaz] = useState([]);
  useEffect(() => { getHazards().then(setHaz); }, []);
  const search = async () => { setBusy(true); setErr(''); try { setRes(await geocode(q)); } catch (e) { setErr('Căutarea a eșuat. Verifică internetul.'); } setBusy(false); };
  const pick = async (d) => {
    setBusy(true); setErr('');
    try { setRoute(await safeRoute(pos, d, haz)); navigation.goBack(); } catch (e) { setErr('Nu am putut calcula ruta.'); setBusy(false); }
  };
  return (
    <Screen nav={navigation} title="Destinație">
      <Field autoFocus value={q} onChangeText={setQ} onSubmitEditing={search} returnKeyType="search" placeholder="Caută o adresă sau un oraș" />
      {busy && <ActivityIndicator color={C.dark} style={{ marginTop: 20 }} />}
      {!!err && <Text style={{ color: C.danger, marginTop: 10 }}>{err}</Text>}
      <FlatList data={res} keyboardShouldPersistTaps="handled" keyExtractor={(_, i) => String(i)} renderItem={({ item }) => (
        <TouchableOpacity onPress={() => pick(item)} style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 14, borderBottomWidth: 1, borderColor: C.light }}>
          <Ionicons name="location" size={22} color={C.mid} /><Text numberOfLines={2} style={{ flex: 1, marginLeft: 12, color: C.text }}>{item.name}</Text>
        </TouchableOpacity>
      )} />
    </Screen>
  );
}
