from flask import Flask, render_template, request, jsonify
import threading
import time
from collections import deque
from enum import Enum
import json

app = Flask(__name__)

class ElevatorState(Enum):
    IDLE = "idle"
    MOVING_UP = "moving_up"
    MOVING_DOWN = "moving_down"
    DOORS_OPENING = "doors_opening"
    DOORS_CLOSING = "doors_closing"
    DOORS_OPEN = "doors_open"
    MAINTENANCE = "maintenance"

class Direction(Enum):
    UP = 1
    DOWN = -1
    NONE = 0

class PetriNet:
    """Réseau de Petri pour modéliser les états de l'ascenseur"""
    def __init__(self):
        # Places (états)
        self.places = {
            'idle': 1,  # Ascenseur au repos
            'moving': 0,  # Ascenseur en mouvement
            'doors_operation': 0,  # Opération des portes
            'occupied': 0,  # Ascenseur occupé
        }
        
        # Transitions possibles
        self.transitions = {
            'start_moving': self.can_start_moving,
            'stop_moving': self.can_stop_moving,
            'open_doors': self.can_open_doors,
            'close_doors': self.can_close_doors,
        }
    
    def can_start_moving(self):
        return self.places['idle'] > 0 and self.places['doors_operation'] == 0
    
    def can_stop_moving(self):
        return self.places['moving'] > 0
    
    def can_open_doors(self):
        return self.places['idle'] > 0 and self.places['doors_operation'] == 0
    
    def can_close_doors(self):
        return self.places['doors_operation'] > 0
    
    def fire_transition(self, transition):
        if transition in self.transitions and self.transitions[transition]():
            if transition == 'start_moving':
                self.places['idle'] -= 1
                self.places['moving'] += 1
            elif transition == 'stop_moving':
                self.places['moving'] -= 1
                self.places['idle'] += 1
            elif transition == 'open_doors':
                self.places['idle'] -= 1
                self.places['doors_operation'] += 1
            elif transition == 'close_doors':
                self.places['doors_operation'] -= 1
                self.places['idle'] += 1
            return True
        return False

class Elevator:
    def __init__(self):
        self.current_floor = 1
        self.target_floors = set()
        self.state = ElevatorState.IDLE
        self.direction = Direction.NONE
        self.passengers = 0
        self.max_passengers = 10
        self.max_floors = 10
        self.doors_open = False
        self.petri_net = PetriNet()
        self.up_requests = [False] * (self.max_floors + 1)  # Demandes montée par étage
        self.down_requests = [False] * (self.max_floors + 1)  # Demandes descente par étage
        self.floor_requests = [False] * (self.max_floors + 1)  # Demandes internes par étage
        self.moving = False
        self.lock = threading.Lock()
    
    def add_floor_request(self, floor):
        """Ajouter une demande d'étage depuis l'intérieur de l'ascenseur"""
        with self.lock:
            if 1 <= floor <= self.max_floors and floor != self.current_floor:
                self.floor_requests[floor] = True
                self.target_floors.add(floor)
                return True
            return False
    
    def add_call_request(self, floor, direction):
        """Ajouter une demande d'appel depuis un étage"""
        with self.lock:
            if 1 <= floor <= self.max_floors:
                if direction == Direction.UP:
                    self.up_requests[floor] = True
                elif direction == Direction.DOWN:
                    self.down_requests[floor] = True
                self.target_floors.add(floor)
                return True
            return False
    
    def get_next_floor(self):
        """Déterminer le prochain étage selon l'algorithme SCAN"""
        if not self.target_floors:
            return None
        
        if self.direction == Direction.UP or self.direction == Direction.NONE:
            # Chercher le plus proche étage au-dessus
            floors_above = [f for f in self.target_floors if f > self.current_floor]
            if floors_above:
                return min(floors_above)
            
            # Si pas d'étage au-dessus, prendre le plus haut en dessous
            floors_below = [f for f in self.target_floors if f < self.current_floor]
            if floors_below:
                self.direction = Direction.DOWN
                return max(floors_below)
        
        elif self.direction == Direction.DOWN:
            # Chercher le plus proche étage en dessous
            floors_below = [f for f in self.target_floors if f < self.current_floor]
            if floors_below:
                return max(floors_below)
            
            # Si pas d'étage en dessous, prendre le plus bas au-dessus
            floors_above = [f for f in self.target_floors if f > self.current_floor]
            if floors_above:
                self.direction = Direction.UP
                return min(floors_above)
        
        return None
    
    def should_stop_at_floor(self, floor):
        """Vérifier si l'ascenseur doit s'arrêter à cet étage"""
        # Arrêt si demande interne
        if self.floor_requests[floor]:
            return True
        
        # Arrêt si demande externe dans la même direction
        if self.direction == Direction.UP and self.up_requests[floor]:
            return True
        elif self.direction == Direction.DOWN and self.down_requests[floor]:
            return True
        
        # Arrêt si c'est le dernier étage dans cette direction
        if self.direction == Direction.UP:
            floors_above = [f for f in self.target_floors if f > floor]
            if not floors_above and (self.up_requests[floor] or self.down_requests[floor]):
                return True
        elif self.direction == Direction.DOWN:
            floors_below = [f for f in self.target_floors if f < floor]
            if not floors_below and (self.up_requests[floor] or self.down_requests[floor]):
                return True
        
        return False
    
    def clear_requests_at_floor(self, floor):
        """Effacer les demandes pour l'étage actuel"""
        self.floor_requests[floor] = False
        
        if self.direction == Direction.UP:
            self.up_requests[floor] = False
        elif self.direction == Direction.DOWN:
            self.down_requests[floor] = False
        else:
            # Si pas de direction claire, effacer les deux
            self.up_requests[floor] = False
            self.down_requests[floor] = False
        
        if floor in self.target_floors:
            self.target_floors.remove(floor)
    
    def move_to_floor(self, target_floor):
        """Déplacer l'ascenseur vers l'étage cible"""
        if target_floor == self.current_floor:
            return
        
        # Déterminer la direction
        if target_floor > self.current_floor:
            self.direction = Direction.UP
        else:
            self.direction = Direction.DOWN
        
        # Démarrer le mouvement avec le réseau de Petri
        if self.petri_net.fire_transition('start_moving'):
            self.state = ElevatorState.MOVING_UP if self.direction == Direction.UP else ElevatorState.MOVING_DOWN
            self.moving = True
            
            # Simuler le déplacement étage par étage
            while self.current_floor != target_floor:
                time.sleep(2)  # Temps de déplacement entre étages
                
                if self.direction == Direction.UP:
                    self.current_floor += 1
                else:
                    self.current_floor -= 1
                
                # Vérifier si on doit s'arrêter à cet étage
                if self.should_stop_at_floor(self.current_floor):
                    self.stop_at_current_floor()
                    if self.current_floor == target_floor:
                        break
            
            # Arrêter le mouvement
            self.petri_net.fire_transition('stop_moving')
            self.moving = False
            self.state = ElevatorState.IDLE
            
            # Si on n'est pas encore arrivé, s'arrêter à l'étage final
            if self.current_floor == target_floor and self.should_stop_at_floor(target_floor):
                self.stop_at_current_floor()
    
    def stop_at_current_floor(self):
        """Arrêter l'ascenseur à l'étage actuel"""
        if self.petri_net.fire_transition('open_doors'):
            self.state = ElevatorState.DOORS_OPENING
            time.sleep(1)
            
            self.state = ElevatorState.DOORS_OPEN
            self.doors_open = True
            self.clear_requests_at_floor(self.current_floor)
            
            # Garder les portes ouvertes pendant 5 secondes
            time.sleep(5)
            
            self.state = ElevatorState.DOORS_CLOSING
            time.sleep(1)
            
            if self.petri_net.fire_transition('close_doors'):
                self.doors_open = False
                self.state = ElevatorState.IDLE
    
    def run(self):
        """Boucle principale de l'ascenseur"""
        while True:
            if self.target_floors and not self.moving:
                next_floor = self.get_next_floor()
                if next_floor:
                    threading.Thread(target=self.move_to_floor, args=(next_floor,)).start()
            
            time.sleep(1)
    
    def get_status(self):
        """Retourner le statut actuel de l'ascenseur"""
        return {
            'current_floor': self.current_floor,
            'state': self.state.value,
            'direction': self.direction.value,
            'passengers': self.passengers,
            'doors_open': self.doors_open,
            'target_floors': list(self.target_floors),
            'up_requests': [i for i, req in enumerate(self.up_requests) if req],
            'down_requests': [i for i, req in enumerate(self.down_requests) if req],
            'floor_requests': [i for i, req in enumerate(self.floor_requests) if req],
            'petri_places': self.petri_net.places
        }

# Instance globale de l'ascenseur
elevator = Elevator()

# Démarrer le thread de l'ascenseur
elevator_thread = threading.Thread(target=elevator.run, daemon=True)
elevator_thread.start()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/status')
def get_status():
    return jsonify(elevator.get_status())

@app.route('/call', methods=['POST'])
def call_elevator():
    data = request.json
    floor = data.get('floor', 1)
    direction = data.get('direction', 'up')
    
    dir_enum = Direction.UP if direction == 'up' else Direction.DOWN
    
    if elevator.add_call_request(floor, dir_enum):
        return jsonify({'success': True, 'message': f'Ascenseur appelé à l\'étage {floor}'})
    else:
        return jsonify({'success': False, 'message': 'Demande invalide'})

@app.route('/floor_request', methods=['POST'])
def floor_request():
    data = request.json
    floor = data.get('floor', 1)
    
    if elevator.add_floor_request(floor):
        return jsonify({'success': True, 'message': f'Demande d\'étage {floor} ajoutée'})
    else:
        return jsonify({'success': False, 'message': 'Demande invalide'})

@app.route('/passengers', methods=['POST'])
def update_passengers():
    data = request.json
    change = data.get('change', 0)
    
    new_count = elevator.passengers + change
    if 0 <= new_count <= elevator.max_passengers:
        elevator.passengers = new_count
        return jsonify({'success': True, 'passengers': elevator.passengers})
    else:
        return jsonify({'success': False, 'message': 'Nombre de passagers invalide'})

if __name__ == '__main__':
    app.run(debug=True, threaded=True)