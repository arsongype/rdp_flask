import time
from enum import Enum
from typing import Dict, List, Optional, Tuple

class ElevatorState(Enum):
    GROUND_FLOOR = "RDC"
    FIRST_FLOOR = "1er"
    SECOND_FLOOR = "2e"
    THIRD_FLOOR = "3e"
    FOURTH_FLOOR = "4e"
    FIFTH_FLOOR = "5e"
    SIXTH_FLOOR = "6e"
    SEVENTH_FLOOR = "7e"
    EIGHTH_FLOOR = "8e"
    NINTH_FLOOR = "9e"
    TENTH_FLOOR = "10e"
    MOVING_UP = "Montée"
    MOVING_DOWN = "Descente"
    IDLE = "Attente"

class Transition(Enum):
    MOVE_UP = "T1"
    MOVE_DOWN = "T2" 
    ARRIVE = "T3"
    CALL = "T4"
    OPEN_DOOR = "T5"
    CLOSE_DOOR = "T6"

class ElevatorPetriNet:
    def __init__(self, max_floors=10):
        """Initialise le réseau de Petri de l'ascenseur"""
        if max_floors < 1 or max_floors > 50:
            raise ValueError("Le nombre d'étages doit être entre 1 et 50")
            
        self.max_floors = max_floors
        self.reset()
        
    def reset(self):
        """Remet le réseau à l'état initial"""
        # Places représentant les étages (dynamiques selon max_floors)
        self.places = {}
        
        # Initialise les places pour chaque étage
        for i in range(self.max_floors + 1):  # 0 à max_floors
            self.places[f'P{i}_FLOOR'] = 1 if i == 0 else 0
            
        # Places système
        self.places.update({
            'P_MOVING': 0,        # Ascenseur en mouvement
            'P_CALL': 0,          # Appel en cours
            'P_DOOR_OPEN': 0,     # Portes ouvertes
            'P_DOOR_CLOSED': 1    # Portes fermées (état initial)
        })
        
        # File d'attente des appels avec priorités
        self.call_queue: List[Dict] = []
        
        # Historique des transitions
        self.history: List[Dict] = []
        
        # État actuel
        self.current_floor = 0
        self.is_moving = False
        self.doors_open = False
        self.direction = None
        self.target_floor = None
        
    def get_current_floor(self) -> int:
        """Retourne l'étage actuel de l'ascenseur"""
        for i in range(self.max_floors + 1):
            if self.places.get(f'P{i}_FLOOR', 0) == 1:
                return i
        return self.current_floor  # Si en mouvement
            
    def get_elevator_state(self) -> ElevatorState:
        """Retourne l'état actuel de l'ascenseur"""
        if self.places['P_MOVING'] == 1:
            return ElevatorState.MOVING_UP if self.direction == 'up' else ElevatorState.MOVING_DOWN
        
        current_floor = self.get_current_floor()
        
        # États des étages étendus pour 10 étages
        floor_states = [
            ElevatorState.GROUND_FLOOR,   # 0
            ElevatorState.FIRST_FLOOR,    # 1
            ElevatorState.SECOND_FLOOR,   # 2
            ElevatorState.THIRD_FLOOR,    # 3
            ElevatorState.FOURTH_FLOOR,   # 4
            ElevatorState.FIFTH_FLOOR,    # 5
            ElevatorState.SIXTH_FLOOR,    # 6
            ElevatorState.SEVENTH_FLOOR,  # 7
            ElevatorState.EIGHTH_FLOOR,   # 8
            ElevatorState.NINTH_FLOOR,    # 9
            ElevatorState.TENTH_FLOOR     # 10
        ]
        
        if 0 <= current_floor < len(floor_states):
            return floor_states[current_floor]
        else:
            # Pour les étages au-delà de 10, on retourne une représentation générique
            return ElevatorState.IDLE
            
    def get_floor_name(self, floor: int) -> str:
        """Retourne le nom d'un étage"""
        if floor == 0:
            return "RDC"
        elif floor == 1:
            return "1er étage"
        else:
            return f"{floor}e étage"
            
    def is_transition_enabled(self, transition: str, target_floor: Optional[int] = None) -> bool:
        """Vérifie si une transition est possible"""
        current_floor = self.get_current_floor()
        
        if transition == Transition.MOVE_UP.value:
            # Peut monter si pas au dernier étage et portes fermées
            return (current_floor < self.max_floors and 
                   self.places['P_MOVING'] == 0 and 
                   self.places['P_DOOR_CLOSED'] == 1)
                   
        elif transition == Transition.MOVE_DOWN.value:
            # Peut descendre si pas au RDC et portes fermées
            return (current_floor > 0 and 
                   self.places['P_MOVING'] == 0 and 
                   self.places['P_DOOR_CLOSED'] == 1)
                   
        elif transition == Transition.ARRIVE.value:
            # Peut arriver si en mouvement
            return self.places['P_MOVING'] == 1
            
        elif transition == Transition.CALL.value:
            # Peut appeler si un étage cible est spécifié et valide
            return target_floor is not None and 0 <= target_floor <= self.max_floors
            
        elif transition == Transition.OPEN_DOOR.value:
            # Peut ouvrir si portes fermées et pas en mouvement
            return (self.places['P_DOOR_CLOSED'] == 1 and 
                   self.places['P_MOVING'] == 0)
                   
        elif transition == Transition.CLOSE_DOOR.value:
            # Peut fermer si portes ouvertes
            return self.places['P_DOOR_OPEN'] == 1
            
        return False
        
    def fire_transition(self, transition: str, target_floor: Optional[int] = None) -> Dict:
        """Déclenche une transition du réseau de Petri"""
        if not self.is_transition_enabled(transition, target_floor):
            return {
                "success": False,
                "message": f"Transition {transition} non permise dans l'état actuel"
            }
            
        result = self._execute_transition(transition, target_floor)
        
        # Enregistrer dans l'historique
        self.history.append({
            "transition": transition,
            "target_floor": target_floor,
            "timestamp": time.time(),
            "from_floor": self.get_current_floor() if transition != Transition.ARRIVE.value else None,
            "result": result["message"]
        })
        
        return result
        
    def _execute_transition(self, transition: str, target_floor: Optional[int] = None) -> Dict:
        """Exécute la transition spécifiée"""
        if transition == Transition.MOVE_UP.value:
            return self._move_up()
        elif transition == Transition.MOVE_DOWN.value:
            return self._move_down()
        elif transition == Transition.ARRIVE.value:
            return self._arrive()
        elif transition == Transition.CALL.value:
            return self._call_elevator(target_floor)
        elif transition == Transition.OPEN_DOOR.value:
            return self._open_doors()
        elif transition == Transition.CLOSE_DOOR.value:
            return self._close_doors()
            
        return {"success": False, "message": "Transition inconnue"}
        
    def _move_up(self) -> Dict:
        """Fait monter l'ascenseur"""
        current_floor = self.get_current_floor()
        
        if current_floor >= self.max_floors:
            return {"success": False, "message": f"Déjà au dernier étage ({self.get_floor_name(self.max_floors)})"}
            
        # Retirer le token de l'étage actuel
        self.places[f'P{current_floor}_FLOOR'] = 0
        
        # Ajouter token de mouvement
        self.places['P_MOVING'] = 1
        self.direction = 'up'
        self.is_moving = True
        
        target_floor_name = self.get_floor_name(current_floor + 1)
        return {
            "success": True,
            "message": f"Ascenseur monte du {self.get_floor_name(current_floor)} vers le {target_floor_name}"
        }
        
    def _move_down(self) -> Dict:
        """Fait descendre l'ascenseur"""
        current_floor = self.get_current_floor()
        
        if current_floor <= 0:
            return {"success": False, "message": "Déjà au rez-de-chaussée"}
            
        # Retirer le token de l'étage actuel
        self.places[f'P{current_floor}_FLOOR'] = 0
        
        # Ajouter token de mouvement
        self.places['P_MOVING'] = 1
        self.direction = 'down'
        self.is_moving = True
        
        target_floor_name = self.get_floor_name(current_floor - 1)
        return {
            "success": True,
            "message": f"Ascenseur descend du {self.get_floor_name(current_floor)} vers le {target_floor_name}"
        }
        
    def _arrive(self) -> Dict:
        """Fait arriver l'ascenseur à destination"""
        if not self.direction:
            return {"success": False, "message": "Direction inconnue"}
            
        current_floor = self.get_current_floor()
        
        # Calculer le nouvel étage
        if self.direction == 'up':
            new_floor = min(current_floor + 1, self.max_floors)
        else:
            new_floor = max(current_floor - 1, 0)
            
        # Retirer token de mouvement
        self.places['P_MOVING'] = 0
        
        # Ajouter token au nouvel étage
        self.places[f'P{new_floor}_FLOOR'] = 1
            
        self.current_floor = new_floor
        self.is_moving = False
        self.direction = None
        
        # Traiter les appels en attente pour cet étage
        self.call_queue = [call for call in self.call_queue if call['floor'] != new_floor]
        
        return {
            "success": True,
            "message": f"Ascenseur arrivé au {self.get_floor_name(new_floor)}"
        }
        
    def _call_elevator(self, target_floor: int) -> Dict:
        """Appelle l'ascenseur à un étage"""
        if target_floor < 0 or target_floor > self.max_floors:
            return {
                "success": False,
                "message": f"Étage invalide. Doit être entre 0 (RDC) et {self.max_floors}"
            }
            
        current_floor = self.get_current_floor()
        
        if current_floor == target_floor and not self.is_moving:
            return {
                "success": True,
                "message": f"Ascenseur déjà au {self.get_floor_name(target_floor)}"
            }
            
        # Ajouter à la file d'attente si pas déjà présent
        if not any(call['floor'] == target_floor for call in self.call_queue):
            self.call_queue.append({
                'floor': target_floor,
                'timestamp': time.time(),
                'distance': abs(target_floor - current_floor)
            })
            
            # Trier par distance (algorithme SSTF - Shortest Seek Time First)
            self.call_queue.sort(key=lambda x: x['distance'])
            
        self.places['P_CALL'] = 1 if self.call_queue else 0
        
        return {
            "success": True,
            "message": f"Appel enregistré pour le {self.get_floor_name(target_floor)}"
        }
        
    def _open_doors(self) -> Dict:
        """Ouvre les portes de l'ascenseur"""
        self.places['P_DOOR_CLOSED'] = 0
        self.places['P_DOOR_OPEN'] = 1
        self.doors_open = True
        
        current_floor_name = self.get_floor_name(self.get_current_floor())
        return {
            "success": True,
            "message": f"Portes ouvertes au {current_floor_name}"
        }
        
    def _close_doors(self) -> Dict:
        """Ferme les portes de l'ascenseur"""
        self.places['P_DOOR_OPEN'] = 0
        self.places['P_DOOR_CLOSED'] = 1
        self.doors_open = False
        
        current_floor_name = self.get_floor_name(self.get_current_floor())
        return {
            "success": True,
            "message": f"Portes fermées au {current_floor_name}"
        }
        
    def call_elevator(self, floor: int) -> Dict:
        """Interface simplifiée pour appeler l'ascenseur"""
        if not 0 <= floor <= self.max_floors:
            return {
                "success": False,
                "message": f"Étage invalide (0-{self.max_floors} seulement)"
            }
            
        return self.fire_transition(Transition.CALL.value, floor)
        
    def get_state(self) -> Dict:
        """Retourne l'état des places (compatibilité)"""
        return self.places.copy()
        
    def get_full_state(self) -> Dict:
        """Retourne l'état complet du système"""
        return {
            "places": self.places.copy(),
            "current_floor": self.get_current_floor(),
            "elevator_state": self.get_elevator_state().value,
            "is_moving": self.is_moving,
            "doors_open": self.doors_open,
            "direction": self.direction,
            "call_queue": [call['floor'] for call in self.call_queue],
            "call_queue_details": self.call_queue.copy(),
            "max_floors": self.max_floors,
            "enabled_transitions": [
                t.value for t in Transition 
                if self.is_transition_enabled(t.value)
            ],
            "history_count": len(self.history),
            "floor_name": self.get_floor_name(self.get_current_floor())
        }
        
    def get_next_destination(self) -> Optional[int]:
        """Retourne la prochaine destination selon l'algorithme d'optimisation"""
        if not self.call_queue:
            return None
            
        current_floor = self.get_current_floor()
        
        # Mise à jour des distances
        for call in self.call_queue:
            call['distance'] = abs(call['floor'] - current_floor)
            
        # Tri par distance (SSTF - Shortest Seek Time First)
        self.call_queue.sort(key=lambda x: x['distance'])
        
        return self.call_queue[0]['floor'] if self.call_queue else None
        
    def auto_process_calls(self) -> List[Dict]:
        """Traite automatiquement les appels en attente"""
        results = []
        processed_count = 0
        max_operations = 50  # Limite de sécurité
        
        while self.call_queue and not self.is_moving and processed_count < max_operations:
            next_floor = self.get_next_destination()
            if next_floor is None:
                break
                
            current_floor = self.get_current_floor()
            processed_count += 1
            
            # Déplacer l'ascenseur vers la destination
            if next_floor > current_floor:
                # Monter étage par étage
                while current_floor < next_floor and processed_count < max_operations:
                    result = self.fire_transition(Transition.MOVE_UP.value)
                    results.append(result)
                    if result['success']:
                        result = self.fire_transition(Transition.ARRIVE.value)
                        results.append(result)
                        current_floor = self.get_current_floor()
                        processed_count += 2
                    else:
                        break
                        
            elif next_floor < current_floor:
                # Descendre étage par étage
                while current_floor > next_floor and processed_count < max_operations:
                    result = self.fire_transition(Transition.MOVE_DOWN.value)
                    results.append(result)
                    if result['success']:
                        result = self.fire_transition(Transition.ARRIVE.value)
                        results.append(result)
                        current_floor = self.get_current_floor()
                        processed_count += 2
                    else:
                        break
            else:
                # Déjà au bon étage
                self.call_queue = [call for call in self.call_queue if call['floor'] != next_floor]
                results.append({
                    "success": True,
                    "message": f"Déjà au {self.get_floor_name(next_floor)}"
                })
                
        return results
        
    def get_statistics(self) -> Dict:
        """Retourne des statistiques d'utilisation"""
        if not self.history:
            return {"message": "Aucune donnée historique"}
            
        # Compter les transitions par type
        transition_counts = {}
        for record in self.history:
            transition = record.get("transition", "unknown")
            transition_counts[transition] = transition_counts.get(transition, 0) + 1
            
        # Étages les plus visités
        floor_visits = {}
        for record in self.history:
            if record.get("transition") == Transition.ARRIVE.value:
                # Calculer l'étage d'arrivée basé sur la direction
                pass  # Logic complexe, à implémenter si nécessaire
                
        return {
            "total_transitions": len(self.history),
            "transition_counts": transition_counts,
            "current_state": {
                "floor": self.get_current_floor(),
                "floor_name": self.get_floor_name(self.get_current_floor()),
                "is_moving": self.is_moving,
                "doors_open": self.doors_open,
                "pending_calls": len(self.call_queue)
            },
            "system_config": {
                "max_floors": self.max_floors,
                "total_levels": self.max_floors + 1
            }
        }