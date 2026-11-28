import React, { useRef, useState } from 'react';
import {
  View, Text, FlatList, TextInput, TouchableOpacity, KeyboardAvoidingView,
  Platform, ActivityIndicator, ScrollView,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { Screen, Btn, Card, C, s, shadow } from '../theme';
import { useApp } from '../app-context';
import { sendChat } from '../chatApi';

const ROLES = [
  ['ngo', 'ONG'], ['logistics', 'Logistică'], ['authority', 'Autoritate'],
  ['civil_protection', 'Prot. civilă'], ['mountain_rescue', 'Salvamont'], ['reporter', 'Reporter'],
];
const TOOL_LABEL = { get_risk_predictions: 'predicții', get_hazards_nearby: 'hazarduri', geocode_place: 'căutare loc' };
const STARTERS = [
  'Explică riscurile din locația mea în următoarele 48 de ore',
  'De ce este recomandată această rută alternativă?',
  'Fă-mi un plan de pregătire pentru o inundație',
  'Ce s-ar întâmpla dacă zona inundată s-ar extinde?',
];

export default function Chat({ navigation }) {
  const { plan, pos, destination, route } = useApp();
  const [role, setRole] = useState('ngo');
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const list = useRef(null);

  if (plan !== 'pro' && plan !== 'org') {
    return (
      <Screen nav={navigation} title="SafeWay AI">
        <Card style={{ marginTop: 30, alignItems: 'center' }}>
          <Ionicons name="lock-closed" size={40} color={C.dark} />
          <Text style={{ fontSize: 18, fontWeight: '800', color: C.dark, marginTop: 10 }}>Disponibil în Pro și Organizație</Text>
          <Text style={[s.muted, { textAlign: 'center', marginTop: 6 }]}>
            Asistentul explică predicțiile, riscurile din zona ta și rutele alternative.
          </Text>
        </Card>
        <Btn title="Vezi planurile" onPress={() => navigation.navigate('Plans')} />
      </Screen>
    );
  }

  const buildContext = () => ({
    position: pos ? { lat: pos.lat, lon: pos.lon } : null,
    destination: destination ? { name: destination.name, lat: destination.lat, lon: destination.lon } : null,
    route: route ? {
      status: route.status, message: route.message, detour_found: route.detour_found,
      alternatives: (route.alternatives || []).slice(0, 4).map((a) => ({
        km: a.km, minutes: a.minutes, blocked: a.blocked, risk: a.risk,
        is_detour: a.is_detour, min_hazard_distance_m: a.min_hazard_distance_m,
      })),
    } : null,
  });

  const send = async (q) => {
    const content = (q ?? text).trim();
    if (!content || busy) return;
    const next = [...msgs, { role: 'user', content }];
    setMsgs(next); setText(''); setBusy(true);
    try {
      const res = await sendChat({
        messages: next.filter((m) => !m.error).map(({ role: r, content: c }) => ({ role: r, content: c })),
        plan, role, context: buildContext(),
      });
      setMsgs([...next, { role: 'assistant', content: res.reply, tools: res.tools_used }]);
    } catch (e) {
      setMsgs([...next, { role: 'assistant', content: `Eroare: ${e.message}`, error: true }]);
    } finally {
      setBusy(false);
    }
  };

  const Bubble = ({ item }) => {
    const mine = item.role === 'user';
    return (
      <View style={{ alignItems: mine ? 'flex-end' : 'flex-start', marginVertical: 5 }}>
        <View style={{
          maxWidth: '86%', padding: 12, borderRadius: 16,
          backgroundColor: mine ? C.dark : item.error ? '#FADBD8' : '#fff', ...(mine ? {} : shadow),
        }}>
          <Text style={{ color: mine ? '#fff' : C.text, fontSize: 15 }}>{item.content}</Text>
          {!!item.tools?.length && (
            <Text style={{ color: C.mid, fontSize: 11, marginTop: 6 }}>
              Date folosite: {item.tools.map((t) => TOOL_LABEL[t] || t).join(', ')}
            </Text>
          )}
        </View>
      </View>
    );
  };

  return (
    <Screen nav={navigation} title="SafeWay AI">
      <View style={{ height: 40 }}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false}>
          {ROLES.map(([id, label]) => (
            <TouchableOpacity key={id} onPress={() => setRole(id)} style={{
              paddingHorizontal: 14, justifyContent: 'center', borderRadius: 20, marginRight: 8,
              backgroundColor: role === id ? C.dark : '#fff',
            }}>
              <Text style={{ color: role === id ? '#fff' : C.dark, fontWeight: '700' }}>{label}</Text>
            </TouchableOpacity>
          ))}
        </ScrollView>
      </View>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <FlatList
          ref={list}
          data={msgs}
          keyExtractor={(_, i) => String(i)}
          renderItem={({ item }) => <Bubble item={item} />}
          onContentSizeChange={() => list.current?.scrollToEnd({ animated: true })}
          keyboardShouldPersistTaps="handled"
          ListEmptyComponent={(
            <View style={{ marginTop: 16 }}>
              <Text style={[s.muted, { marginBottom: 6 }]}>Încearcă una dintre întrebări:</Text>
              {STARTERS.map((q) => (
                <Card key={q} onPress={() => send(q)} style={{ paddingVertical: 12 }}>
                  <Text style={{ color: C.dark, fontWeight: '600' }}>{q}</Text>
                </Card>
              ))}
            </View>
          )}
          ListFooterComponent={busy ? <ActivityIndicator color={C.dark} style={{ margin: 12 }} /> : null}
        />
        <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: 6 }}>
          <TextInput
            value={text} onChangeText={setText} onSubmitEditing={() => send()} returnKeyType="send"
            placeholder="Întreabă SafeWay AI..." placeholderTextColor="#7C97A6" multiline
            style={[s.input, { flex: 1, maxHeight: 110, marginRight: 8 }]}
          />
          <TouchableOpacity onPress={() => send()} disabled={busy} style={{
            width: 48, height: 48, borderRadius: 24, backgroundColor: C.dark,
            alignItems: 'center', justifyContent: 'center', opacity: busy ? 0.5 : 1,
          }}>
            <Ionicons name="send" size={20} color="#fff" />
          </TouchableOpacity>
        </View>
        <Text style={{ color: '#5B7686', fontSize: 11, textAlign: 'center', marginVertical: 6 }}>
          Asistent experimental. Nu înlocuiește 112 sau instrucțiunile autorităților.
        </Text>
      </KeyboardAvoidingView>
    </Screen>
  );
}
