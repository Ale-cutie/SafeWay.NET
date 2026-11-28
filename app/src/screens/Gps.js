import React, { useEffect, useRef, useState } from 'react';
import { View, Text, TouchableOpacity, StyleSheet } from 'react-native';
import MapView, { Circle, Marker, Polyline, UrlTile } from 'react-native-maps';
import * as Location from 'expo-location';
import { Ionicons } from '@expo/vector-icons';
import { SafeAreaView } from 'react-native-safe-area-context';
import { C, shadow } from '../theme';
import { getHazards, getPredictions, CENTER } from '../api';
import { useApp } from '../app-context';

export default function Gps({ navigation }) {
  const { pos, setPos, route } = useApp();
  const map = useRef(null);

  const [haz, setHaz] = useState([]);
  const [pred, setPred] = useState([]);
  const [now, setNow] = useState(new Date());
  const [locationGranted, setLocationGranted] = useState(false);

  useEffect(() => {
    let active = true;

    getHazards()
      .then((data) => {
        if (active) setHaz(data);
      })
      .catch((error) => console.warn('Hazards error:', error.message));

    getPredictions()
      .then((data) => {
        if (active) setPred(data);
      })
      .catch((error) => console.warn('Predictions error:', error.message));

    const t = setInterval(() => setNow(new Date()), 30000);

    async function initializeLocation() {
      try {
        const { status } =
          await Location.requestForegroundPermissionsAsync();

        if (status !== 'granted') {
          console.warn('Location permission denied.');
          return;
        }

        if (!active) return;

        setLocationGranted(true);

        const enabled = await Location.hasServicesEnabledAsync();

        if (!enabled) {
          console.warn('Location services are disabled.');
          return;
        }

        let l = null;

        try {
          l = await Location.getCurrentPositionAsync({
            accuracy: Location.Accuracy.Balanced,
          });
        } catch (error) {
          console.warn('Current GPS unavailable:', error.message);
        }

        if (!l) {
          try {
            l = await Location.getLastKnownPositionAsync({
              maxAge: 60000,
              requiredAccuracy: 200,
            });
          } catch (error) {
            console.warn('Last known GPS unavailable:', error.message);
          }
        }

        if (!l || !active) {
          console.warn('No GPS position available. Keeping default position.');
          return;
        }

        const p = {
          lat: l.coords.latitude,
          lon: l.coords.longitude,
        };

        setPos(p);
        Object.assign(CENTER, p);

        console.log('GPS position:', p);

      } catch (error) {
        console.warn('Location initialization error:', error.message);
      }
    }

    initializeLocation();

    return () => {
      active = false;
      clearInterval(t);
    };
  }, []);

  useEffect(() => {
    if (route && route.pts && route.pts.length > 0) {
      map.current?.fitToCoordinates(
        route.pts.map((p) => ({
          latitude: p.lat,
          longitude: p.lon,
        })),
        {
          edgePadding: {
            top: 140,
            bottom: 200,
            left: 40,
            right: 40,
          },
        }
      );
    }
  }, [route]);

  const hh = now.toTimeString().slice(0, 5);

  return (
    <View style={{ flex: 1, backgroundColor: C.bg }}>

      <MapView
        ref={map}
        style={StyleSheet.absoluteFill}
        region={{
          latitude: pos.lat,
          longitude: pos.lon,
          latitudeDelta: 0.3,
          longitudeDelta: 0.3,
        }}
        showsUserLocation={locationGranted}
      >

        <UrlTile
          urlTemplate="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maximumZ={19}
        />

        {/* TODO: strat Sentinel/Copernicus */}

        {haz.map((h) => (
          <Circle
            key={'h' + h.id}
            center={{
              latitude: h.lat,
              longitude: h.lon,
            }}
            radius={h.radius_m}
            fillColor="rgba(192,57,43,0.3)"
            strokeColor={C.danger}
          />
        ))}

        {pred.map((p) => (
          <Marker
            key={'p' + p.id}
            coordinate={{
              latitude: p.lat,
              longitude: p.lon,
            }}
            title={p.label}
            pinColor="orange"
          />
        ))}

        {route && route.pts && (
          <Polyline
            coordinates={route.pts.map((p) => ({
              latitude: p.lat,
              longitude: p.lon,
            }))}
            strokeColor={route.risk ? C.danger : C.dark}
            strokeWidth={6}
          />
        )}

      </MapView>

      <SafeAreaView
        pointerEvents="box-none"
        style={{
          flex: 1,
          justifyContent: 'space-between',
        }}
      >

        <View
          style={{
            flexDirection: 'row',
            alignItems: 'center',
            padding: 14,
          }}
        >

          <TouchableOpacity
            onPress={() => navigation.goBack()}
            style={st.round}
          >
            <Ionicons
              name="arrow-back"
              size={22}
              color={C.dark}
            />
          </TouchableOpacity>

          <TouchableOpacity
            activeOpacity={0.9}
            onPress={() => navigation.navigate('GpsRoute')}
            style={st.search}
          >
            <Ionicons
              name="search"
              size={20}
              color={C.mid}
            />

            <Text
              style={{
                marginLeft: 10,
                color: '#5B7686',
              }}
            >
              Unde mergem?
            </Text>
          </TouchableOpacity>

        </View>

        <View style={st.bottom}>

          <Text
            style={{
              fontSize: 26,
              fontWeight: '800',
              color: C.dark,
            }}
          >
            {hh}
          </Text>

          <Text
            style={{
              color: '#5B7686',
              flex: 1,
              textAlign: 'right',
            }}
          >
            {route
              ? `${route.km} km • ${route.minutes} min\n${
                  route.risk
                    ? '⚠ trece prin zone de risc'
                    : '✔ evită zonele de risc cunoscute'
                }`
              : 'Alege o destinație'}
          </Text>

        </View>

      </SafeAreaView>

    </View>
  );
}

const st = StyleSheet.create({
  round: {
    width: 46,
    height: 46,
    borderRadius: 23,
    backgroundColor: '#fff',
    alignItems: 'center',
    justifyContent: 'center',
    ...shadow,
  },

  search: {
    flex: 1,
    marginLeft: 10,
    height: 46,
    borderRadius: 23,
    backgroundColor: '#fff',
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 16,
    ...shadow,
  },

  bottom: {
    margin: 14,
    padding: 18,
    borderRadius: 22,
    backgroundColor: '#fff',
    flexDirection: 'row',
    alignItems: 'center',
    ...shadow,
  },
});