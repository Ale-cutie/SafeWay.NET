import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState
} from 'react';

import {
  ActivityIndicator,
  Modal,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View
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
  CENTER,
  dist,
  formatDistance,
  formatDuration,
  createGpsDemoHazards,
  getHazards,
  getHazardStatus,
  getPredictions,
  isValidPosition,
  remainingRouteMetrics,
  safeRoute
} from '../api';

import { useApp } from '../app-context';


const mapPoint = ([lon, lat]) => ({
  latitude: lat,
  longitude: lon
});

const REROUTE_COOLDOWN_MS = 15000;
const STEP_ADVANCE_RADIUS_M = 35;
const ARRIVAL_RADIUS_M = 35;

const maneuverIcon = (step) => {
  const type = (step?.type || '').toLowerCase();
  const mod = (step?.modifier || '').toLowerCase();

  if (type === 'arrive') return 'flag';
  if (type === 'depart') return 'navigate';
  if (type.includes('roundabout') || type.includes('rotary')) return 'sync';
  if (mod.includes('uturn')) return 'return-down-back';
  if (mod.includes('left')) return 'arrow-back';
  if (mod.includes('right')) return 'arrow-forward';
  return 'arrow-up';
};

const ClockDisplay = () => {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <Text style={st.clock}>
      {now.toTimeString().slice(0, 5)}
    </Text>
  );
};


export default function Gps({ navigation }) {

  const {
    pos,
    setPos,
    route,
    setRoute,
    destination,
    setDestination,
    clearRoute
  } = useApp();

  const map = useRef(null);
  const centered = useRef(false);
  const lastRerouteAt = useRef(0);
  const reroutingRef = useRef(false);

  const [haz, setHaz] = useState([]);
  const [pred, setPred] = useState([]);

  const [locationGranted, setLocationGranted] = useState(false);
  const [gpsError, setGpsError] = useState('');
  const [dataStatus, setDataStatus] = useState('unknown');
  const [demoMessage, setDemoMessage] = useState('');

  const [selectedIndex, setSelectedIndex] = useState(0);
  const [navigating, setNavigating] = useState(false);
  const [followCamera, setFollowCamera] = useState(true);
  const [stepIndex, setStepIndex] = useState(0);
  const [arrived, setArrived] = useState(false);
  const [rerouting, setRerouting] = useState(false);
  const [routeBusy, setRouteBusy] = useState(false);
  const [routeError, setRouteError] = useState('');
  const [showStepsModal, setShowStepsModal] = useState(false);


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
          setGpsError('Permisiunea pentru locație a fost refuzată.');
          return;
        }

        setLocationGranted(true);

        const enabled =
          await Location.hasServicesEnabledAsync();

        if (!enabled) {
          setGpsError('Activează GPS-ul pe dispozitiv.');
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
              timeInterval: 2500,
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
          setGpsError('GPS indisponibil: ' + error.message);
        }
      }

    };

    startGPS();

    return () => {
      active = false;
      subscription?.remove();
    };

  }, [setPos]);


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
      } catch {
        if (!active) return;
        setDataStatus('unavailable');
      }
    };

    loadHazards();

    const timer = setInterval(loadHazards, 60000);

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


  // Reset route UI state when a brand-new route arrives

  useEffect(() => {
    setSelectedIndex(0);
    setStepIndex(0);
    setArrived(false);
    setRouteError('');
    if (route?.status === 'no_acceptable_route') {
      setNavigating(false);
      setShowStepsModal(false);
    }
    if (!route) {
      setNavigating(false);
      setShowStepsModal(false);
    }
  }, [route]);


  const alternatives = useMemo(() => {
    if (Array.isArray(route?.alternatives) && route.alternatives.length > 0) {
      return route.alternatives;
    }
    return route?.recommended ? [route.recommended] : [];
  }, [route]);

  const safeIndex =
    selectedIndex < alternatives.length ? selectedIndex : 0;

  const visibleRoute = alternatives[safeIndex] || null;
  const canNavigate =
    Boolean(visibleRoute) &&
    !visibleRoute.blocked &&
    route?.status !== 'no_acceptable_route';

  const steps = visibleRoute?.steps || [];
  const upcomingIndex =
    steps.length > 1
      ? Math.min(stepIndex + 1, steps.length - 1)
      : 0;
  const upcomingStep = steps[upcomingIndex] || null;

  const destCoords = useMemo(() => {
    if (destination && Number.isFinite(destination.lat) && Number.isFinite(destination.lon)) {
      return { lat: destination.lat, lon: destination.lon };
    }
    if (visibleRoute?.pts?.length) {
      return visibleRoute.pts[visibleRoute.pts.length - 1];
    }
    return null;
  }, [destination, visibleRoute]);


  // Fit map to selected route when not actively following user

  useEffect(() => {

    if (navigating || !visibleRoute?.pts?.length) return;

    map.current?.fitToCoordinates(
      visibleRoute.pts.map(p => ({
        latitude: p.lat,
        longitude: p.lon
      })),
      {
        edgePadding: {
          top: 170,
          bottom: 270,
          left: 50,
          right: 50
        },
        animated: true
      }
    );

  }, [route, safeIndex, navigating, visibleRoute]);


  // Live turn-by-turn progress, camera follow, arrival & automatic rerouting

  const liveMetrics = useMemo(() => {
    if (!navigating || !visibleRoute || !gpsValid) return null;
    return remainingRouteMetrics(pos, visibleRoute);
  }, [navigating, visibleRoute, gpsValid, pos]);

  const distanceToNextManeuver = useMemo(() => {
    if (!navigating || !gpsValid) return null;
    if (upcomingStep?.location) {
      return dist(pos, upcomingStep.location);
    }
    const currentSeg = steps[stepIndex];
    return currentSeg?.distance_m ?? null;
  }, [navigating, gpsValid, pos, upcomingStep, steps, stepIndex]);

  useEffect(() => {

    if (!navigating || !gpsValid || !visibleRoute) return;

    if (followCamera) {
      const heading =
        Number.isFinite(pos.heading) && pos.heading >= 0
          ? pos.heading
          : 0;
      if (map.current?.animateCamera) {
        map.current.animateCamera(
          {
            center: {
              latitude: pos.lat,
              longitude: pos.lon
            },
            heading,
            pitch: 35,
            zoom: 16.5
          },
          { duration: 600 }
        );
      } else {
        map.current?.animateToRegion({
          latitude: pos.lat,
          longitude: pos.lon,
          latitudeDelta: 0.008,
          longitudeDelta: 0.008
        }, 600);
      }
    }

    if (destCoords && dist(pos, destCoords) <= ARRIVAL_RADIUS_M) {
      setArrived(true);
      setStepIndex(Math.max(0, steps.length - 1));
      return;
    }

    if (steps.length > 1) {
      const lookAheadLimit = Math.min(steps.length - 1, stepIndex + 3);
      for (let idx = lookAheadLimit; idx > stepIndex; idx--) {
        const loc = steps[idx]?.location;
        if (loc && dist(pos, loc) <= STEP_ADVANCE_RADIUS_M) {
          setStepIndex(idx);
          break;
        }
      }
    }

    const offRouteThreshold = Math.max(75, (pos.accuracy || 0) * 1.5);
    const nowMs = Date.now();

    if (
      liveMetrics &&
      liveMetrics.offRouteMeters > offRouteThreshold &&
      destCoords &&
      !arrived &&
      !reroutingRef.current &&
      nowMs - lastRerouteAt.current > REROUTE_COOLDOWN_MS
    ) {
      reroutingRef.current = true;
      lastRerouteAt.current = nowMs;
      setRerouting(true);

      safeRoute(pos, destCoords, {
        includePredictions: Boolean(destination?.includePredictions)
      })
        .then((newRoute) => {
          setRoute(newRoute);
          setSelectedIndex(0);
          setStepIndex(0);
        })
        .catch(() => {
          // Keep current route if transient reroute request fails
        })
        .finally(() => {
          reroutingRef.current = false;
          setRerouting(false);
        });
    }

  }, [
    navigating,
    gpsValid,
    pos,
    visibleRoute,
    followCamera,
    destCoords,
    steps,
    stepIndex,
    liveMetrics,
    arrived,
    destination,
    setRoute
  ]);


  const centerOnUser = useCallback(() => {

    if (!gpsValid) return;

    setFollowCamera(true);
    map.current?.animateToRegion({
      latitude: pos.lat,
      longitude: pos.lon,
      latitudeDelta: navigating ? 0.008 : 0.02,
      longitudeDelta: navigating ? 0.008 : 0.02
    }, 600);

  }, [gpsValid, pos, navigating]);


  const loadGpsDemoHazards = async () => {
    if (routeBusy) return;
    if (!gpsValid) {
      setRouteError('Așteaptă fix-ul GPS pentru a încărca zonele demo.');
      return;
    }
    if (!destination || !Number.isFinite(destination.lat) || !Number.isFinite(destination.lon)) {
      setRouteError('Alege o destinație înainte să încarci hazardele demo.');
      return;
    }

    setRouteBusy(true);
    setRouteError('');
    setDemoMessage('');
    try {
      const result = await createGpsDemoHazards(pos, destination);
      setHaz(result.hazards);
      setDataStatus(result.status || 'demo');
      setRoute(null);
      const updatedRoute = await safeRoute(pos, destination, {
        includePredictions: Boolean(destination.includePredictions)
      });
      setRoute(updatedRoute);
      setDemoMessage('Zonele demo au fost plasate pe traseu; ruta a fost recalculată.');
    } catch (error) {
      setRouteError(error.message || 'Nu s-au putut încărca zonele demo.');
    } finally {
      setRouteBusy(false);
    }
  };


  const handleMapLongPress = async (event) => {
    const coord = event?.nativeEvent?.coordinate;
    if (!coord || routeBusy) return;

    if (!gpsValid) {
      setRouteError('Așteaptă fix-ul GPS pentru a calcula ruta.');
      return;
    }

    const target = {
      name: `${coord.latitude.toFixed(5)}, ${coord.longitude.toFixed(5)}`,
      lat: coord.latitude,
      lon: coord.longitude,
      includePredictions: false
    };

    setRouteBusy(true);
    setRouteError('');

    try {
      const result = await safeRoute(pos, target);
      setDestination(target);
      setRoute(result);
    } catch (error) {
      setRouteError(error.message || 'Nu s-a putut calcula ruta.');
    } finally {
      setRouteBusy(false);
    }
  };


  const toggleNavigation = () => {
    if (!navigating && !canNavigate) return;
    if (!visibleRoute) return;
    if (navigating) {
      setNavigating(false);
      setFollowCamera(false);
      return;
    }
    setArrived(false);
    setStepIndex(0);
    setFollowCamera(true);
    setNavigating(true);
  };


  const handleClearRoute = () => {
    setNavigating(false);
    setShowStepsModal(false);
    setRouteError('');
    clearRoute();
  };


  const routeColorFor = (r) => {
    if (!r) return C.mid;
    if (r.blocked) return C.danger;
    if (route?.status === 'review_required') return '#16803C';
    return '#E67E22';
  };

  const activeColor = routeColorFor(visibleRoute);

  const getRouteMessage = () => {

    if (!route) {
      return 'Caută o destinație sau ține apăsat pe hartă';
    }

    if (arrived) {
      return 'Ai ajuns la destinație';
    }

    if (route.status !== 'no_acceptable_route' && visibleRoute?.blocked) {
      return `Atenție: intersectează ${visibleRoute.risk} zonă/zone de risc`;
    }

    switch (route.status) {

      case 'no_acceptable_route':
        return 'Nicio rută fără intersecție cu zonele de risc';

      case 'unverified':
        return visibleRoute?.is_detour
          ? 'Ocolire calculată · date hazard neverificate (DEMO)'
          : 'Rută liberă față de hazarde DEMO (neverificată)';

      case 'review_required':
        return visibleRoute?.is_detour
          ? 'Ocolire sigură calculată · necesită confirmare operator'
          : 'Fără intersecții cu zonele de risc';

      default:
        return 'Informații rută indisponibile';

    }

  };


  const displayedKm =
    navigating && liveMetrics
      ? formatDistance(liveMetrics.remainingMeters)
      : visibleRoute
        ? `${visibleRoute.km} km`
        : null;

  const displayedDuration =
    navigating && liveMetrics
      ? formatDuration(liveMetrics.remainingMinutes)
      : visibleRoute
        ? formatDuration(visibleRoute.minutes)
        : null;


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
        showsCompass
        onLongPress={handleMapLongPress}
        onPanDrag={() => {
          if (navigating && followCamera) {
            setFollowCamera(false);
          }
        }}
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
                coordinates={polygon[0].map(mapPoint)}
                holes={polygon.slice(1).map(ring => ring.map(mapPoint))}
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
            Number.isFinite(Number(p.lon)) &&
            !(
              Math.abs(Number(p.lat) - gridLat) < 0.001 &&
              Math.abs(Number(p.lon) - gridLon) < 0.001
            )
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
              fillColor="rgba(255, 0, 0, 0.2)"
              strokeWidth={2}
              zIndex={1}
            />
          ))
        }


        {/* Inactive alternative routes */}

        {alternatives.map((alt, idx) => {
          if (idx === safeIndex || !alt?.pts?.length) return null;
          return (
            <Polyline
              key={`alt-${idx}-${alt.distance_m ?? alt.km}-${alt.pts.length}`}
              coordinates={alt.pts.map(p => ({
                latitude: p.lat,
                longitude: p.lon
              }))}
              strokeColor={
                alt.blocked
                  ? 'rgba(192, 57, 43, 0.45)'
                  : 'rgba(27, 73, 96, 0.45)'
              }
              strokeWidth={4}
              lineDashPattern={[8, 6]}
              tappable
              onPress={() => {
                setSelectedIndex(idx);
                setStepIndex(0);
              }}
              zIndex={3}
            />
          );
        })}


        {/* Active selected route */}

        {visibleRoute?.pts?.length > 0 && (
          <Polyline
            key={`active-${safeIndex}-${visibleRoute.distance_m ?? visibleRoute.km}-${visibleRoute.pts.length}`}
            coordinates={visibleRoute.pts.map(p => ({
              latitude: p.lat,
              longitude: p.lon
            }))}
            strokeColor={activeColor}
            strokeWidth={6}
            zIndex={5}
          />
        )}


        {/* Destination marker */}

        {destCoords && (
          <Marker
            key={`destination-${destCoords.lat.toFixed(5)}-${destCoords.lon.toFixed(5)}`}
            coordinate={{
              latitude: destCoords.lat,
              longitude: destCoords.lon
            }}
            title={destination?.name || 'Destinație'}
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


            <View style={st.search}>
              <TouchableOpacity
                onPress={() => navigation.navigate('GpsRoute')}
                style={st.searchInner}
              >
                <Ionicons
                  name="search"
                  size={20}
                  color={C.mid}
                />
                <Text
                  numberOfLines={1}
                  style={st.searchText}
                >
                  {destination?.name || 'Unde mergem?'}
                </Text>
              </TouchableOpacity>
              {routeBusy && (
                <ActivityIndicator size="small" color={C.dark} />
              )}
              {!!route && !routeBusy && (
                <TouchableOpacity
                  onPress={handleClearRoute}
                  hitSlop={10}
                >
                  <Ionicons name="close-circle" size={20} color={C.mid} />
                </TouchableOpacity>
              )}
            </View>

          </View>


          {/* Turn-by-turn navigation banner OR GPS status card */}

          {navigating && upcomingStep ? (
            <View style={st.navBanner}>
              <View style={st.navIconBox}>
                <Ionicons
                  name={arrived ? 'flag' : maneuverIcon(upcomingStep)}
                  size={26}
                  color="#fff"
                />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={st.navDistance}>
                  {rerouting
                    ? 'Se recalculează ruta...'
                    : arrived
                      ? 'Destinație atinsă'
                      : distanceToNextManeuver != null
                        ? `În ${formatDistance(distanceToNextManeuver)}`
                        : 'Urmează'}
                </Text>
                <Text numberOfLines={2} style={st.navInstruction}>
                  {arrived
                    ? (destination?.name || 'Ai ajuns la destinație')
                    : upcomingStep.instruction}
                </Text>
              </View>
              {steps.length > 0 && (
                <TouchableOpacity
                  onPress={() => setShowStepsModal(true)}
                  style={st.stepsPill}
                >
                  <Ionicons name="list" size={18} color={C.dark} />
                  <Text style={st.stepsPillText}>Pași</Text>
                </TouchableOpacity>
              )}
            </View>
          ) : (
            <View style={st.statusCard}>
              <Text style={{
                color: gpsValid ? '#16803C' : C.danger,
                fontWeight: '600'
              }}>
                {gpsValid
                  ? `GPS activ · ±${Math.round(pos.accuracy)} m`
                  : gpsError || 'Se așteaptă semnalul GPS...'}
              </Text>
              <Text style={st.dataText}>
                Date hazard: {dataStatus}
              </Text>
              <TouchableOpacity
                disabled={!gpsValid || routeBusy}
                onPress={loadGpsDemoHazards}
                style={{
                  marginTop: 8,
                  paddingVertical: 9,
                  paddingHorizontal: 12,
                  borderRadius: 9,
                  backgroundColor: '#C0392B',
                  opacity: !gpsValid || routeBusy ? 0.55 : 1,
                  flexDirection: 'row',
                  alignItems: 'center',
                  justifyContent: 'center'
                }}
              >
                {routeBusy && (
                  <ActivityIndicator size="small" color="#fff" style={{ marginRight: 8 }} />
                )}
                <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>
                  Încarcă 4 zone demo pe traseu
                </Text>
              </TouchableOpacity>
              {!!demoMessage && (
                <Text style={{ color: '#16803C', fontSize: 11, marginTop: 6 }}>
                  {demoMessage}
                </Text>
              )}
              {!!routeError && (
                <Text style={st.routeErrText}>
                  {routeError}
                </Text>
              )}
            </View>
          )}

        </View>


        <View pointerEvents="box-none">

          <TouchableOpacity
            style={st.locationButton}
            onPress={centerOnUser}
          >
            <Ionicons
              name={navigating && followCamera ? 'navigate' : 'locate'}
              size={24}
              color={navigating && followCamera ? '#16803C' : C.dark}
            />
          </TouchableOpacity>


          {/* Route alternatives selector */}

          {alternatives.length > 1 && !navigating && (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              style={{ flexGrow: 0 }}
              contentContainerStyle={st.altScroll}
            >
              {alternatives.map((alt, idx) => {
                const selected = idx === safeIndex;
                const altColor = routeColorFor(alt);
                return (
                  <TouchableOpacity
                    key={`pill-${idx}-${alt.distance_m ?? alt.km}`}
                    onPress={() => {
                      setSelectedIndex(idx);
                      setStepIndex(0);
                    }}
                    style={[
                      st.altPill,
                      selected && {
                        borderColor: altColor,
                        borderWidth: 2,
                        backgroundColor: '#fff'
                      }
                    ]}
                  >
                    <View style={st.altPillHeader}>
                      <Text style={st.altTitle}>
                        {alt.is_detour ? `Ocolire ${idx + 1}` : `Ruta ${idx + 1}`}
                      </Text>
                      <Text style={[st.altBadge, { color: altColor }]}>
                        {alt.blocked ? `${alt.risk} risc` : 'Liberă'}
                      </Text>
                    </View>
                    <Text style={st.altMeta}>
                      {alt.km} km • {formatDuration(alt.minutes)}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </ScrollView>
          )}


          <View style={st.bottom}>

            <ClockDisplay />

            <View style={{ flex: 1, marginLeft: 14 }}>

              {visibleRoute && (
                <Text style={st.routeInfo}>
                  {displayedKm}
                  {' • '}
                  {displayedDuration}
                </Text>
              )}

              <Text style={{
                color: route ? activeColor : C.mid,
                fontSize: 13,
                fontWeight: route ? '600' : '400'
              }}>
                {getRouteMessage()}
              </Text>

            </View>

            {visibleRoute && (
              <View style={st.bottomActions}>
                {!navigating && canNavigate && steps.length > 0 && (
                  <TouchableOpacity
                    onPress={() => setShowStepsModal(true)}
                    style={st.iconActionBtn}
                  >
                    <Ionicons name="list" size={20} color={C.dark} />
                  </TouchableOpacity>
                )}
                {(navigating || canNavigate) && (
                  <TouchableOpacity
                    onPress={toggleNavigation}
                    style={[
                      st.navBtn,
                      { backgroundColor: navigating ? C.danger : C.dark }
                    ]}
                  >
                    <Ionicons
                      name={navigating ? 'stop' : 'navigate'}
                      size={18}
                      color="#fff"
                    />
                    <Text style={st.navBtnText}>
                      {navigating ? 'Stop' : 'Start'}
                    </Text>
                  </TouchableOpacity>
                )}
              </View>
            )}

          </View>

        </View>

      </SafeAreaView>


      {/* Turn-by-turn steps list modal */}

      <Modal
        visible={showStepsModal}
        animationType="slide"
        transparent
        onRequestClose={() => setShowStepsModal(false)}
      >
        <View style={st.modalBackdrop}>
          <View style={st.modalCard}>
            <View style={st.modalHeader}>
              <Text style={st.modalTitle}>
                Instrucțiuni pas cu pas
              </Text>
              <TouchableOpacity
                onPress={() => setShowStepsModal(false)}
                hitSlop={10}
              >
                <Ionicons name="close" size={24} color={C.dark} />
              </TouchableOpacity>
            </View>

            <ScrollView showsVerticalScrollIndicator={false}>
              {steps.map((step, idx) => {
                const active = navigating && idx === upcomingIndex;
                return (
                  <View
                    key={`step-${idx}`}
                    style={[
                      st.stepRow,
                      active && st.stepRowActive
                    ]}
                  >
                    <View style={st.stepIconWrap}>
                      <Ionicons
                        name={maneuverIcon(step)}
                        size={18}
                        color={active ? '#fff' : C.dark}
                      />
                    </View>
                    <View style={{ flex: 1 }}>
                      <Text style={[
                        st.stepText,
                        active && { color: C.dark, fontWeight: '800' }
                      ]}>
                        {step.instruction}
                      </Text>
                      {step.distance_m > 0 && (
                        <Text style={st.stepSub}>
                          {formatDistance(step.distance_m)}
                        </Text>
                      )}
                    </View>
                  </View>
                );
              })}
            </ScrollView>
          </View>
        </View>
      </Modal>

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

  searchInner: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center'
  },

  searchText: {
    flex: 1,
    marginLeft: 10,
    marginRight: 6,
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
    color: '#5B7686',
    fontSize: 12
  },

  routeErrText: {
    marginTop: 4,
    color: C.danger,
    fontSize: 12,
    fontWeight: '600'
  },

  navBanner: {
    marginHorizontal: 14,
    padding: 14,
    backgroundColor: C.dark,
    borderRadius: 16,
    flexDirection: 'row',
    alignItems: 'center',
    ...shadow
  },

  navIconBox: {
    width: 46,
    height: 46,
    borderRadius: 14,
    backgroundColor: 'rgba(255,255,255,0.16)',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12
  },

  navDistance: {
    color: C.light,
    fontSize: 13,
    fontWeight: '700'
  },

  navInstruction: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '800',
    marginTop: 2
  },

  stepsPill: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#fff',
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: 12,
    marginLeft: 8
  },

  stepsPillText: {
    color: C.dark,
    fontWeight: '700',
    fontSize: 12,
    marginLeft: 4
  },

  locationButton: {
    alignSelf: 'flex-end',
    width: 50,
    height: 50,
    marginRight: 14,
    marginBottom: 8,
    borderRadius: 25,
    backgroundColor: '#fff',
    justifyContent: 'center',
    alignItems: 'center',
    ...shadow
  },

  altScroll: {
    paddingHorizontal: 14,
    paddingBottom: 8
  },

  altPill: {
    backgroundColor: 'rgba(255,255,255,0.92)',
    borderRadius: 14,
    paddingHorizontal: 14,
    paddingVertical: 10,
    marginRight: 10,
    minWidth: 145,
    borderWidth: 1,
    borderColor: C.light,
    ...shadow
  },

  altPillHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center'
  },

  altTitle: {
    fontWeight: '800',
    color: C.dark,
    fontSize: 13
  },

  altBadge: {
    fontWeight: '700',
    fontSize: 11,
    marginLeft: 8
  },

  altMeta: {
    color: '#5B7686',
    fontSize: 12,
    marginTop: 4,
    fontWeight: '600'
  },

  bottom: {
    marginHorizontal: 14,
    marginBottom: 14,
    padding: 16,
    borderRadius: 22,
    backgroundColor: '#fff',
    flexDirection: 'row',
    alignItems: 'center',
    ...shadow
  },

  clock: {
    fontSize: 22,
    fontWeight: '800',
    color: C.dark
  },

  routeInfo: {
    fontSize: 16,
    fontWeight: '800',
    marginBottom: 3,
    color: C.dark
  },

  bottomActions: {
    flexDirection: 'row',
    alignItems: 'center',
    marginLeft: 10
  },

  iconActionBtn: {
    width: 40,
    height: 40,
    borderRadius: 12,
    backgroundColor: C.bg,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 8
  },

  navBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 14
  },

  navBtnText: {
    color: '#fff',
    fontWeight: '800',
    fontSize: 13,
    marginLeft: 6
  },

  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(11,42,58,0.45)',
    justifyContent: 'flex-end'
  },

  modalCard: {
    backgroundColor: '#fff',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    maxHeight: '72%',
    padding: 20
  },

  modalHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 14
  },

  modalTitle: {
    fontSize: 18,
    fontWeight: '800',
    color: C.dark
  },

  stepRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 12,
    paddingHorizontal: 10,
    borderBottomWidth: 1,
    borderColor: C.light,
    borderRadius: 12
  },

  stepRowActive: {
    backgroundColor: C.bg
  },

  stepIconWrap: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: C.bg,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 12
  },

  stepText: {
    color: C.text,
    fontSize: 14,
    fontWeight: '600'
  },

  stepSub: {
    color: C.mid,
    fontSize: 12,
    marginTop: 2
  }

});
