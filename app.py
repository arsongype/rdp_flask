from flask import Flask, jsonify, request, render_template
from petri_net import ElevatorPetriNet
import logging
import time

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
# Initialise l'ascenseur avec 10 étages (RDC + 10 étages = 11 niveaux total)
elevator = ElevatorPetriNet(max_floors=10)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/state", methods=["GET"])
def get_state():
    """Retourne l'état complet du réseau de Petri"""
    try:
        return jsonify(elevator.get_full_state())
    except Exception as e:
        logger.error(f"Erreur lors de la récupération de l'état: {e}")
        return jsonify({"error": "Erreur serveur"}), 500

@app.route("/transition", methods=["POST"])
def trigger_transition():
    """Déclenche une transition dans le réseau de Petri"""
    try:
        data = request.json
        if not data or "transition" not in data:
            return jsonify({"error": "Transition manquante"}), 400
       
        transition = data.get("transition")
        target_floor = data.get("target_floor")
       
        result = elevator.fire_transition(transition, target_floor)
       
        return jsonify({
            "success": result["success"],
            "message": result["message"],
            "state": elevator.get_full_state()
        })
    except Exception as e:
        logger.error(f"Erreur lors du déclenchement de transition: {e}")
        return jsonify({"error": "Erreur serveur"}), 500

@app.route("/reset", methods=["POST"])
def reset_elevator():
    """Remet l'ascenseur à l'état initial"""
    try:
        elevator.reset()
        return jsonify({
            "success": True,
            "message": "Ascenseur remis à l'état initial",
            "state": elevator.get_full_state()
        })
    except Exception as e:
        logger.error(f"Erreur lors de la réinitialisation: {e}")
        return jsonify({"error": "Erreur serveur"}), 500

@app.route("/call", methods=["POST"])
def call_elevator():
    """Appelle l'ascenseur à un étage spécifique"""
    try:
        data = request.json
        if not data or "floor" not in data:
            return jsonify({"error": "Étage manquant"}), 400
       
        floor = data.get("floor")
        
        # Validation de l'étage
        if not isinstance(floor, int) or floor < 0 or floor > elevator.max_floors:
            return jsonify({
                "error": f"Étage invalide. Doit être entre 0 et {elevator.max_floors}"
            }), 400
        
        result = elevator.call_elevator(floor)
       
        return jsonify({
            "success": result["success"],
            "message": result["message"],
            "state": elevator.get_full_state()
        })
    except Exception as e:
        logger.error(f"Erreur lors de l'appel: {e}")
        return jsonify({"error": "Erreur serveur"}), 500

@app.route("/auto_process", methods=["POST"])
def auto_process_calls():
    """NOUVELLE ROUTE: Traite automatiquement tous les appels en attente"""
    try:
        if not elevator.call_queue:
            return jsonify({
                "success": True,
                "message": "Aucun appel en attente à traiter",
                "state": elevator.get_full_state()
            })
        
        initial_queue_size = len(elevator.call_queue)
        logger.info(f"Début du traitement automatique - {initial_queue_size} appels en attente")
        
        # Traitement séquentiel des appels
        processed_calls = 0
        max_iterations = 50  # Limite de sécurité
        
        while elevator.call_queue and processed_calls < max_iterations:
            current_floor = elevator.get_current_floor()
            next_floor = elevator.get_next_destination()
            
            if next_floor is None:
                break
                
            logger.info(f"Traitement: étage {current_floor} -> étage {next_floor}")
            
            # Déplacement vers l'étage cible
            moves_needed = abs(next_floor - current_floor)
            
            for _ in range(moves_needed):
                current_floor = elevator.get_current_floor()
                
                if current_floor == next_floor:
                    break
                    
                # Choisir la direction
                if next_floor > current_floor:
                    # Monter
                    if elevator.is_transition_enabled('T1'):
                        move_result = elevator.fire_transition('T1')
                        if move_result['success'] and elevator.is_transition_enabled('T3'):
                            arrive_result = elevator.fire_transition('T3')
                            logger.info(f"Montée: {move_result['message']} -> {arrive_result['message']}")
                        else:
                            logger.error(f"Échec montée: {move_result['message']}")
                            break
                    else:
                        logger.error("Transition T1 (monter) non disponible")
                        break
                        
                elif next_floor < current_floor:
                    # Descendre
                    if elevator.is_transition_enabled('T2'):
                        move_result = elevator.fire_transition('T2')
                        if move_result['success'] and elevator.is_transition_enabled('T3'):
                            arrive_result = elevator.fire_transition('T3')
                            logger.info(f"Descente: {move_result['message']} -> {arrive_result['message']}")
                        else:
                            logger.error(f"Échec descente: {move_result['message']}")
                            break
                    else:
                        logger.error("Transition T2 (descendre) non disponible")
                        break
                        
                # Petite pause pour éviter les boucles infinies
                time.sleep(0.01)
                processed_calls += 1
                
                if processed_calls >= max_iterations:
                    logger.warning("Limite de traitement atteinte")
                    break
            
            # Vérifier si on a atteint la destination
            if elevator.get_current_floor() == next_floor:
                # Retirer l'appel de la queue
                elevator.call_queue = [call for call in elevator.call_queue if call['floor'] != next_floor]
                logger.info(f"Appel pour l'étage {next_floor} traité avec succès")
            else:
                logger.error(f"Impossible d'atteindre l'étage {next_floor}")
                break
        
        final_queue_size = len(elevator.call_queue)
        calls_processed = initial_queue_size - final_queue_size
        
        return jsonify({
            "success": True,
            "message": f"Traitement terminé: {calls_processed} appel(s) traité(s), {final_queue_size} restant(s)",
            "calls_processed": calls_processed,
            "remaining_calls": final_queue_size,
            "state": elevator.get_full_state()
        })
        
    except Exception as e:
        logger.error(f"Erreur lors du traitement automatique: {e}")
        return jsonify({
            "success": False,
            "error": f"Erreur lors du traitement automatique: {str(e)}"
        }), 500

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Route non trouvée"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"error": "Erreur interne du serveur"}), 500

if __name__ == "__main__":
    print("🏢 Démarrage de l'Ascenseur Intelligent")
    print("=" * 50)
    print(f"📊 Configuration: {elevator.max_floors + 1} niveaux (RDC + {elevator.max_floors} étages)")
    print("🌐 Interface web: http://localhost:5000")
    print("🎮 Raccourcis: 0-9 (appels), ↑↓ (mouvement), a (auto), r (reset)")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)