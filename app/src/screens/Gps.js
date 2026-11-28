import React, {
  useEffect,
  useRef,
  useState
} from 'react';

import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet
} from 'react-native';

import MapView, {
  Circle,
  Marker,
  Polygon,
  Polyline
} from 'react-native-maps';

import * as Location from 'expo-location';

import { Ionicons } from '@expo/vector-icons';

import {
  SafeAreaView
} from 'react-native-safe-area-context';

import { C, shadow } from '../theme';

import {
  getHazards,
  getHazardStatus,
  getPredictions,
  isValidPosition,
  CENTER
} from '../api';

import { useApp } from '../app-context';


const mapPoint = ([lon, lat]) => ({
  latitude: lat,
  longitude: lon
});

const formatDuration = (minutes) => {
  const total = Math.round(minutes);

  if (total < 60) {
    return `${total} min`;
  }

  const hours = Math.floor(total / 60);
  const remainingMinutes = total % 60;

  return remainingMinutes === 0
    ? `${hours} h`
    : `${hours} h ${remainingMinutes} min`;
};

export default function Gps({ navigation }) {

  const {
    pos,
    setPos,
    route
  } = useApp();

  const map = useRef(null);

  const centered = useRef(false);

  const [haz, setHaz] = useState([]);
  const [pred, setPred] = useState([]);

  const [now, setNow] = useState(new Date());

  const [locationGranted, setLocationGranted] =
    useState(false);

  const [gpsError, setGpsError] = useState('');

  const [dataStatus, setDataStatus] =
    useState('unknown');


  // GPS tracking

  useEffect(() => {

    let active = true;
    let subscription = null;

    const startGPS = async () => {

      try {

        const permission =
          await Location.requestForegroundPermissionsAsync();

        if (!active) return;

        if (permission.status !== 'granted') {

          setGpsError(
            'Location permission denied.'
          );

          return;

        }

        setLocationGranted(true);

        const enabled =
          await Location.hasServicesEnabledAsync();

        if (!enabled) {

          setGpsError(
            'Please enable GPS.'
          );

          return;

        }

        const updatePosition = (location) => {

          if (!active) return;

          const p = {

            lat: location.coords.latitude,
            lon: location.coords.longitude,

            accuracy: location.coords.accuracy,
            speed: location.coords.speed,
            heading: location.coords.heading,

            timestamp: location.timestamp

          };

          setPos(p);

          Object.assign(CENTER, p);

          setGpsError('');

          if (!centered.current) {

            map.current?.animateToRegion({

              latitude: p.lat,
              longitude: p.lon,

              latitudeDelta: 0.03,
              longitudeDelta: 0.03

            }, 700);

            centered.current = true;

          }

        };

        const watcher =
          await Location.watchPositionAsync(

            {

              accuracy: Location.Accuracy.High,

              timeInterval: 3000,

              distanceInterval: 5

            },

            updatePosition

          );

        if (active) {

          subscription = watcher;

        } else {

          watcher.remove();

        }

      } catch (error) {

        if (active) {

          setGpsError(
            'GPS unavailable: ' + error.message
          );

        }

      }

    };

    startGPS();

    return () => {

      active = false;

      subscription?.remove();

    };

  }, []);


  // Refresh hazard data

  useEffect(() => {

    let active = true;

    const loadHazards = async () => {

      try {

        const [hazards, status] =
          await Promise.all([

            getHazards(),
            getHazardStatus()

          ]);

        if (!active) return;

        setHaz(hazards);
        setDataStatus(status.status);

      } catch (error) {

        if (!active) return;

        setDataStatus('unavailable');

      }

    };

    loadHazards();

    const timer = setInterval(
      loadHazards,
      60000
    );

    return () => {

      active = false;

      clearInterval(timer);

    };

  }, []);


  // Refresh predictions for current GPS area

  const gridLat = Math.round(pos.lat * 10) / 10;
  const gridLon = Math.round(pos.lon * 10) / 10;

  const gpsValid = isValidPosition(pos);

  useEffect(() => {

    if (!gpsValid) return;

    let active = true;

    getPredictions({
      lat: gridLat,
      lon: gridLon
    })

      .then(data => {

        if (active) setPred(data);

      })

      .catch(() => {

        if (active) setPred([]);

      });

    return () => {

      active = false;

    };

  }, [gridLat, gridLon, gpsValid]);


  // Clock and GPS status refresh

  useEffect(() => {

    const timer = setInterval(
      () => setNow(new Date()),
      1000
    );

    return () => clearInterval(timer);

  }, []);


  // Route selected for display

  const visibleRoute =
    route?.recommended ||
    route?.alternatives?.[0] ||
    null;


  // Fit map to route

  useEffect(() => {

    if (!visibleRoute?.pts?.length) return;

    map.current?.fitToCoordinates(

      visibleRoute.pts.map(p => ({

        latitude: p.lat,
        longitude: p.lon

      })),

      {

        edgePadding: {

          top: 160,
          bottom: 220,
          left: 50,
          right: 50

        },

        animated: true

      }

    );

  }, [route]);


  const centerOnUser = () => {

    if (!gpsValid) return;

    map.current?.animateToRegion({

      latitude: pos.lat,
      longitude: pos.lon,

      latitudeDelta: 0.02,
      longitudeDelta: 0.02

    }, 600);

  };


  const getRouteMessage = () => {

    if (!route) {

      return 'Choose a destination';

    }

    switch (route.status) {

      case 'no_acceptable_route':

        return 'No acceptable route found';

      case 'unverified':

        return 'DEMO / Unverified route';

      case 'review_required':

        return 'Operator review required';

      default:

        return 'Route information unavailable';

    }

  };


  const routeColor =
    visibleRoute?.blocked
      ? '#C0392B'
      : '#E67E22';


  return (

    <View style={st.container}>

     <MapView
      ref={map}
      style={StyleSheet.absoluteFill}
      mapType="standard"
      initialRegion={{
        latitude: pos.lat,
        longitude: pos.lon,
        latitudeDelta: 0.3,
        longitudeDelta: 0.3
      }}
      showsUserLocation={locationGranted}
      showsMyLocationButton={false}
    >

        {/* Natural hazard zones */}

        {haz.map((h, index) => {

          if (h.geometry) {

            const polygons =
              h.geometry.type === 'MultiPolygon'

                ? h.geometry.coordinates

                : h.geometry.type === 'Polygon'

                  ? [h.geometry.coordinates]

                  : [];

            return polygons.map((polygon, i) => (

              <Polygon

                key={`polygon-${index}-${i}`}

                coordinates={
                  polygon[0].map(mapPoint)
                }

                holes={
                  polygon.slice(1).map(
                    ring => ring.map(mapPoint)
                  )
                }

                strokeColor={C.danger}

                fillColor="rgba(192,57,43,0.3)"

                strokeWidth={2}

              />

            ));

          }

          if (
            !Number.isFinite(h.lat) ||
            !Number.isFinite(h.lon) ||
            !Number.isFinite(h.radius_m)
          ) return null;

          return (

            <Circle

              key={`hazard-${index}`}

              center={{

                latitude: h.lat,
                longitude: h.lon

              }}

              radius={h.radius_m}

              strokeColor={C.danger}

              fillColor="rgba(192,57,43,0.3)"

            />

          );

        })}


        {/* Predictions */}

        {pred
          .filter(p =>
            p.lat != null &&
            p.lon != null &&
            Number.isFinite(Number(p.lat)) &&
            Number.isFinite(Number(p.lon))
          )
          .map((p, index) => (
            <Circle
              key={`prediction-${p.id ?? index}-${p.lat}-${p.lon}`}
              center={{
                latitude: Number(p.lat),
                longitude: Number(p.lon)
              }}
              radius={10000}
              strokeColor="#FF0000"
              fillColor="rgba(255, 0, 0, 0.25)"
              strokeWidth={3}
              zIndex={2}
            />
          ))
        }

       {/* Route */}

      {visibleRoute?.pts?.length > 0 && (
       <Polyline
          key={`route-${visibleRoute.pts
            .map(p => `${p.lat},${p.lon}`)
            .join(';')}`}
          coordinates={
            visibleRoute.pts.map(p => ({
              latitude: p.lat,
              longitude: p.lon
            }))
          }
          strokeColor={routeColor}
          strokeWidth={6}
        />
      )}


        {/* Destination */}

      {visibleRoute?.pts?.length > 0 && (
        <Marker
          key={`destination-${
            visibleRoute.pts[visibleRoute.pts.length - 1].lat
          }-${
            visibleRoute.pts[visibleRoute.pts.length - 1].lon
          }`}
          coordinate={{
            latitude:
              visibleRoute.pts[
                visibleRoute.pts.length - 1
              ].lat,
            longitude:
              visibleRoute.pts[
                visibleRoute.pts.length - 1
              ].lon
          }}
          title="Route endpoint"
          pinColor="blue"
        />
      )}

      </MapView>


      <SafeAreaView

        pointerEvents="box-none"

        style={st.overlay}

      >

        <View pointerEvents="box-none">

          <View style={st.top}>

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

              onPress={
                () => navigation.navigate('GpsRoute')
              }

              style={st.search}

            >

              <Ionicons

                name="search"

                size={20}

                color={C.mid}

              />

              <Text style={st.searchText}>

                Where are we going?

              </Text>

            </TouchableOpacity>

          </View>


          <View style={st.statusCard}>

            <Text style={{

              color: gpsValid
                ? '#16803C'
                : C.danger

            }}>

              {gpsValid

                ? `GPS active · ±${Math.round(
                    pos.accuracy
                  )} m`

                : gpsError || 'Waiting for GPS...'

              }

            </Text>

            <Text style={st.dataText}>

              Hazard data: {dataStatus}

            </Text>

          </View>

        </View>


        <View pointerEvents="box-none">

          <TouchableOpacity

            style={st.locationButton}

            onPress={centerOnUser}

          >

            <Ionicons

              name="locate"

              size={25}

              color={C.dark}

            />

          </TouchableOpacity>


          <View style={st.bottom}>

            <Text style={st.clock}>

              {now.toTimeString().slice(0, 5)}

            </Text>

            <View style={{ flex: 1, marginLeft: 15 }}>

              {visibleRoute && (

                <Text style={st.routeInfo}>
                  {visibleRoute.km} km
                  {' • '}
                  {formatDuration(visibleRoute.minutes)}
                </Text>

              )}

              <Text style={{

                color: route
                  ? routeColor
                  : C.mid

              }}>

                {getRouteMessage()}

              </Text>

            </View>

          </View>

        </View>

      </SafeAreaView>

    </View>

  );

}


const st = StyleSheet.create({

  container: {

    flex: 1,
    backgroundColor: C.bg

  },

  overlay: {

    flex: 1,
    justifyContent: 'space-between'

  },

  top: {

    flexDirection: 'row',
    alignItems: 'center',
    padding: 14

  },

  round: {

    width: 46,
    height: 46,
    borderRadius: 23,

    backgroundColor: '#fff',

    alignItems: 'center',
    justifyContent: 'center',

    ...shadow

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

    ...shadow

  },

  searchText: {

    marginLeft: 10,
    color: '#5B7686'

  },

  statusCard: {

    marginHorizontal: 14,
    padding: 12,

    backgroundColor: '#fff',
    borderRadius: 12,

    ...shadow

  },

  dataText: {

    marginTop: 4,
    color: '#5B7686'

  },

  locationButton: {

    alignSelf: 'flex-end',

    width: 50,
    height: 50,

    marginRight: 14,

    borderRadius: 25,

    backgroundColor: '#fff',

    justifyContent: 'center',
    alignItems: 'center',

    ...shadow

  },

  bottom: {

    margin: 14,
    padding: 18,

    borderRadius: 22,

    backgroundColor: '#fff',

    flexDirection: 'row',
    alignItems: 'center',

    ...shadow

  },

  clock: {

    fontSize: 26,
    fontWeight: '800',

    color: C.dark

  },

  routeInfo: {

    fontSize: 16,
    fontWeight: '700',

    marginBottom: 5,

    color: C.dark

  }

});