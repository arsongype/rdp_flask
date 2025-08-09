import unittest
import sys
import os

# Ajouter le répertoire parent au path pour importer les modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from petri_net import ElevatorPetriNet, Transition, ElevatorState

class TestElevatorPetriNet(unittest.TestCase):
    
    def setUp(self):
        """Initialise un nouveau réseau de Petri avant chaque test"""
        self.elevator = ElevatorPetriNet()
    
    def test_initial_state(self):
        """Test de l'état initial"""
        self.assertEqual(self.elevator.get_current_floor(), 0)
        self.assertEqual(self.elevator.get_elevator_state(), ElevatorState.GROUND_FLOOR)
        self.assertFalse(self.elevator.is_moving)
        self.assertFalse(self.elevator.doors_open)
        self.assertEqual(len(self.elevator.call_queue), 0)
    
    def test_move_up_from_ground(self):
        """Test de montée depuis le RDC"""
        # L'ascenseur doit pouvoir monter depuis le RDC
        self.assertTrue(self.elevator.is_transition_enabled(Transition.MOVE_UP.value))
        
        result = self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.assertTrue(result["success"])
        self.assertTrue(self.elevator.is_moving)
        self.assertEqual(self.elevator.places['P3_MOVING'], 1)
        self.assertEqual(self.elevator.places['P0_RDC'], 0)
    
    def test_arrive_after_move_up(self):
        """Test d'arrivée après montée"""
        # Monter puis arriver
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        
        self.assertTrue(self.elevator.is_transition_enabled(Transition.ARRIVE.value))
        
        result = self.elevator.fire_transition(Transition.ARRIVE.value)
        self.assertTrue(result["success"])
        self.assertFalse(self.elevator.is_moving)
        self.assertEqual(self.elevator.get_current_floor(), 1)
        self.assertEqual(self.elevator.places['P1_FIRST'], 1)
        self.assertEqual(self.elevator.places['P3_MOVING'], 0)
    
    def test_move_down_from_second_floor(self):
        """Test de descente depuis le 2e étage"""
        # Amener l'ascenseur au 2e étage
        self._move_to_floor(2)
        
        # L'ascenseur doit pouvoir descendre depuis le 2e étage
        self.assertTrue(self.elevator.is_transition_enabled(Transition.MOVE_DOWN.value))
        
        result = self.elevator.fire_transition(Transition.MOVE_DOWN.value)
        self.assertTrue(result["success"])
        self.assertTrue(self.elevator.is_moving)
    
    def test_cannot_move_up_from_top_floor(self):
        """Test qu'on ne peut pas monter du 2e étage"""
        # Amener l'ascenseur au 2e étage
        self._move_to_floor(2)
        
        # Ne doit pas pouvoir monter plus haut
        self.assertFalse(self.elevator.is_transition_enabled(Transition.MOVE_UP.value))
        
        result = self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.assertFalse(result["success"])
    
    def test_cannot_move_down_from_ground_floor(self):
        """Test qu'on ne peut pas descendre du RDC"""
        # L'ascenseur est déjà au RDC
        self.assertFalse(self.elevator.is_transition_enabled(Transition.MOVE_DOWN.value))
        
        result = self.elevator.fire_transition(Transition.MOVE_DOWN.value)
        self.assertFalse(result["success"])
    
    def test_door_operations(self):
        """Test des opérations de porte"""
        # Initialement, les portes sont fermées
        self.assertFalse(self.elevator.doors_open)
        self.assertEqual(self.elevator.places['P6_DOOR_CLOSED'], 1)
        
        # Ouvrir les portes
        result = self.elevator.fire_transition(Transition.OPEN_DOOR.value)
        self.assertTrue(result["success"])
        self.assertTrue(self.elevator.doors_open)
        self.assertEqual(self.elevator.places['P5_DOOR_OPEN'], 1)
        self.assertEqual(self.elevator.places['P6_DOOR_CLOSED'], 0)
        
        # Fermer les portes
        result = self.elevator.fire_transition(Transition.CLOSE_DOOR.value)
        self.assertTrue(result["success"])
        self.assertFalse(self.elevator.doors_open)
        self.assertEqual(self.elevator.places['P5_DOOR_OPEN'], 0)
        self.assertEqual(self.elevator.places['P6_DOOR_CLOSED'], 1)
    
    def test_cannot_move_with_doors_open(self):
        """Test qu'on ne peut pas bouger avec les portes ouvertes"""
        # Ouvrir les portes
        self.elevator.fire_transition(Transition.OPEN_DOOR.value)
        
        # Ne doit pas pouvoir monter avec les portes ouvertes
        self.assertFalse(self.elevator.is_transition_enabled(Transition.MOVE_UP.value))
        
        result = self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.assertFalse(result["success"])
    
    def test_call_elevator(self):
        """Test d'appel d'ascenseur"""
        result = self.elevator.call_elevator(2)
        self.assertTrue(result["success"])
        self.assertIn(2, self.elevator.call_queue)
        self.assertEqual(self.elevator.places['P4_CALL'], 1)
    
    def test_call_elevator_same_floor(self):
        """Test d'appel à l'étage actuel"""
        result = self.elevator.call_elevator(0)  # Déjà au RDC
        self.assertTrue(result["success"])
        self.assertNotIn(0, self.elevator.call_queue)  # Ne doit pas s'ajouter à la queue
    
    def test_call_elevator_invalid_floor(self):
        """Test d'appel à un étage invalide"""
        result = self.elevator.call_elevator(5)
        self.assertFalse(result["success"])
        
        result = self.elevator.call_elevator(-1)
        self.assertFalse(result["success"])
    
    def test_call_queue_processing(self):
        """Test du traitement de la file d'appel"""
        # Appeler au 1er étage
        self.elevator.call_elevator(1)
        self.assertIn(1, self.elevator.call_queue)
        
        # Monter et arriver au 1er
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.elevator.fire_transition(Transition.ARRIVE.value)
        
        # L'appel doit être supprimé de la queue
        self.assertNotIn(1, self.elevator.call_queue)
    
    def test_reset_functionality(self):
        """Test de la fonctionnalité de reset"""
        # Changer l'état de l'ascenseur
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.elevator.fire_transition(Transition.ARRIVE.value)
        self.elevator.call_elevator(2)
        
        # Vérifier que l'état a changé
        self.assertNotEqual(self.elevator.get_current_floor(), 0)
        self.assertGreater(len(self.elevator.call_queue), 0)
        
        # Reset
        self.elevator.reset()
        
        # Vérifier le retour à l'état initial
        self.assertEqual(self.elevator.get_current_floor(), 0)
        self.assertEqual(len(self.elevator.call_queue), 0)
        self.assertFalse(self.elevator.is_moving)
        self.assertFalse(self.elevator.doors_open)
    
    def test_full_state_response(self):
        """Test de la réponse d'état complet"""
        state = self.elevator.get_full_state()
        
        # Vérifier que tous les champs attendus sont présents
        expected_fields = [
            'places', 'current_floor', 'elevator_state', 
            'is_moving', 'doors_open', 'call_queue', 
            'enabled_transitions', 'history_count'
        ]
        
        for field in expected_fields:
            self.assertIn(field, state)
    
    def test_transition_history(self):
        """Test de l'historique des transitions"""
        initial_history_count = len(self.elevator.history)
        
        # Effectuer quelques transitions
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.elevator.fire_transition(Transition.ARRIVE.value)
        
        # Vérifier que l'historique a été mis à jour
        self.assertEqual(len(self.elevator.history), initial_history_count + 2)
        
        # Vérifier le contenu de l'historique
        last_entry = self.elevator.history[-1]
        self.assertEqual(last_entry['transition'], Transition.ARRIVE.value)
        self.assertIn('timestamp', last_entry)
        self.assertIn('result', last_entry)
    
    def test_enabled_transitions(self):
        """Test de la détection des transitions possibles"""
        state = self.elevator.get_full_state()
        enabled = state['enabled_transitions']
        
        # Au RDC avec portes fermées, on doit pouvoir monter et ouvrir les portes
        self.assertIn(Transition.MOVE_UP.value, enabled)
        self.assertIn(Transition.OPEN_DOOR.value, enabled)
        self.assertIn(Transition.CALL.value, enabled)
        
        # On ne doit pas pouvoir descendre ou arriver
        self.assertNotIn(Transition.MOVE_DOWN.value, enabled)
        self.assertNotIn(Transition.ARRIVE.value, enabled)
        self.assertNotIn(Transition.CLOSE_DOOR.value, enabled)
    
    def _move_to_floor(self, target_floor):
        """Méthode utilitaire pour déplacer l'ascenseur à un étage"""
        current_floor = self.elevator.get_current_floor()
        
        while current_floor != target_floor:
            if current_floor < target_floor:
                # Monter
                if self.elevator.doors_open:
                    self.elevator.fire_transition(Transition.CLOSE_DOOR.value)
                self.elevator.fire_transition(Transition.MOVE_UP.value)
                self.elevator.fire_transition(Transition.ARRIVE.value)
                current_floor += 1
            else:
                # Descendre
                if self.elevator.doors_open:
                    self.elevator.fire_transition(Transition.CLOSE_DOOR.value)
                self.elevator.fire_transition(Transition.MOVE_DOWN.value)
                self.elevator.fire_transition(Transition.ARRIVE.value)
                current_floor -= 1

class TestElevatorScenarios(unittest.TestCase):
    """Tests de scénarios complets d'utilisation"""
    
    def setUp(self):
        self.elevator = ElevatorPetriNet()
    
    def test_complete_journey_scenario(self):
        """Test d'un trajet complet RDC -> 2e étage"""
        # État initial : RDC, portes fermées
        self.assertEqual(self.elevator.get_current_floor(), 0)
        
        # Appeler au 2e étage
        result = self.elevator.call_elevator(2)
        self.assertTrue(result["success"])
        
        # Monter au 1er étage
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.elevator.fire_transition(Transition.ARRIVE.value)
        self.assertEqual(self.elevator.get_current_floor(), 1)
        
        # Continuer au 2e étage
        self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.elevator.fire_transition(Transition.ARRIVE.value)
        self.assertEqual(self.elevator.get_current_floor(), 2)
        
        # L'appel doit être traité
        self.assertNotIn(2, self.elevator.call_queue)
    
    def test_door_safety_scenario(self):
        """Test de sécurité des portes"""
        # Ouvrir les portes
        self.elevator.fire_transition(Transition.OPEN_DOOR.value)
        
        # Essayer de monter (doit échouer)
        result = self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.assertFalse(result["success"])
        
        # Fermer les portes puis monter (doit réussir)
        self.elevator.fire_transition(Transition.CLOSE_DOOR.value)
        result = self.elevator.fire_transition(Transition.MOVE_UP.value)
        self.assertTrue(result["success"])

def run_tests():
    """Exécute tous les tests"""
    unittest.main(verbosity=2)

if __name__ == "__main__":
    run_tests()