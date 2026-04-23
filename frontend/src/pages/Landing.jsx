import React from 'react';
import { Link } from 'react-router-dom';

export default function Landing() {
  return (
    <div className="min-h-screen bg-white text-gray-900 font-sans">
      {/* Navigation */}
      <nav className="fixed w-full z-50 bg-white/80 backdrop-blur-md border-b border-gray-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-16">
            <div className="flex items-center gap-2">
              <span className="text-3xl">🛍️</span>
              <span className="text-xl font-extrabold tracking-tight bg-gradient-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">AutoCommerce</span>
            </div>
            <div className="hidden md:flex items-center gap-8 text-sm font-semibold text-gray-600">
              <a href="#features" className="hover:text-indigo-600 transition-colors">Fonctionnalités</a>
              <a href="#how-it-works" className="hover:text-indigo-600 transition-colors">Comment ça marche</a>
              <a href="#pricing" className="hover:text-indigo-600 transition-colors">Tarifs</a>
            </div>
            <div className="flex items-center gap-4">
              <Link to="/login" className="text-sm font-bold text-gray-700 hover:text-indigo-600">Connexion</Link>
              <Link to="/login" className="bg-indigo-600 text-white px-5 py-2.5 rounded-full text-sm font-bold hover:bg-indigo-700 shadow-lg shadow-indigo-200 transition-all">Essai Gratuit</Link>
            </div>
          </div>
        </div>
      </nav>

      {/* Hero Section - Amélioré avec image et WhatsApp mockup */}
      <section className="pt-32 pb-20 px-4">
        <div className="max-w-7xl mx-auto">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            {/* Texte et CTA */}
            <div>
              <div className="inline-block px-4 py-1.5 mb-6 rounded-full bg-indigo-50 border border-indigo-100 text-indigo-700 text-xs font-bold uppercase tracking-widest animate-pulse">
                ✨ Nouvelle Version V5.0 propulsée par l'IA
              </div>
              <h1 className="text-5xl md:text-6xl font-black leading-tight mb-8 tracking-tighter">
                Vendez sur <span className="text-green-500">WhatsApp</span> <br />
                pendant que vous <span className="text-indigo-600 underline decoration-indigo-200 underline-offset-8">dormez</span>.
              </h1>
              <p className="text-xl text-gray-500 mb-10 leading-relaxed">
                La première plateforme e-commerce SaaS qui utilise l'IA Vision pour comprendre vos clients et automatiser vos ventes WhatsApp de A à Z. Conçue en Tunisie, pour vous.
              </p>
              <div className="flex flex-col sm:flex-row gap-4 mb-16">
                <Link to="/login" className="bg-indigo-600 text-white px-8 py-4 rounded-2xl text-lg font-bold hover:bg-indigo-700 shadow-xl shadow-indigo-200 transition-all scale-105 hover:scale-110">
                  Démarrer ma boutique maintenant
                </Link>
                <button className="bg-white text-gray-700 border-2 border-gray-100 px-8 py-4 rounded-2xl text-lg font-bold hover:border-indigo-100 hover:bg-gray-50 transition-all">
                  Voir la démo 🎥
                </button>
              </div>
              {/* Statistiques rapides */}
              <div className="grid grid-cols-3 gap-4 pt-8 border-t border-gray-100">
                <div>
                  <div className="text-2xl font-black text-indigo-600">+65%</div>
                  <p className="text-sm text-gray-500">Taux de conversion</p>
                </div>
                <div>
                  <div className="text-2xl font-black text-indigo-600">24/7</div>
                  <p className="text-sm text-gray-500">Support IA actif</p>
                </div>
                <div>
                  <div className="text-2xl font-black text-indigo-600">100+</div>
                  <p className="text-sm text-gray-500">Boutiques actives</p>
                </div>
              </div>
            </div>

            {/* Images côté droit */}
            <div className="relative">
              {/* WhatsApp Mockup - Centré avec effet */}
              <div className="relative z-10 flex justify-center mb-8">
                <div className="relative w-80 h-auto drop-shadow-2xl">
                  <img 
                    src="/whatsapp-mockup-arabic.png" 
                    alt="WhatsApp Chat Mockup - Messages en Arabe" 
                    className="w-full h-auto rounded-3xl shadow-2xl"
                  />
                </div>
              </div>
              
              {/* Badge de confiance */}
              <div className="absolute bottom-0 left-0 right-0 flex justify-center">
                <div className="bg-white px-6 py-3 rounded-full shadow-lg border border-gray-100 flex items-center gap-2">
                  <span className="text-xl">✅</span>
                  <span className="text-sm font-semibold text-gray-700">Sécurisé et certifié</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Section Tunisie - La Darija au cœur de la technologie */}
      <section className="py-20 bg-gradient-to-r from-blue-50 to-indigo-50">
        <div className="max-w-7xl mx-auto px-4">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            {/* Image héro Tunisie */}
            <div className="order-2 md:order-1">
              <img 
                src="/hero-tunisia.png" 
                alt="Entrepreneurs tunisiens utilisant AutoCommerce" 
                className="rounded-3xl shadow-2xl w-full h-auto"
              />
            </div>

            {/* Contenu */}
            <div className="order-1 md:order-2">
              <div className="inline-block px-4 py-1.5 mb-6 rounded-full bg-red-50 border border-red-100 text-red-700 text-xs font-bold uppercase tracking-widest">
                🇹🇳 Fait en Tunisie
              </div>
              <h2 className="text-4xl md:text-5xl font-black mb-6 leading-tight">
                La Darija Tunisienne : <br />
                Le Cœur de notre Technologie
              </h2>
              <p className="text-lg text-gray-600 mb-8 leading-relaxed">
                Votre assistant IA comprend les nuances du dialecte tunisien (ex: "nheb nechri"). Une communication fluide qui respecte les codes culturels locaux et crée une connexion authentique avec vos clients.
              </p>

              {/* Trois colonnes de bénéfices */}
              <div className="space-y-6">
                <div className="flex gap-4">
                  <div className="flex-shrink-0">
                    <div className="flex items-center justify-center h-12 w-12 rounded-xl bg-green-100">
                      <span className="text-xl">🎯</span>
                    </div>
                  </div>
                  <div>
                    <h3 className="font-bold text-lg mb-2">Compréhension Contextuelle</h3>
                    <p className="text-gray-600">L'IA saisit les nuances du dialecte tunisien pour des réponses naturelles.</p>
                  </div>
                </div>

                <div className="flex gap-4">
                  <div className="flex-shrink-0">
                    <div className="flex items-center justify-center h-12 w-12 rounded-xl bg-blue-100">
                      <span className="text-xl">💬</span>
                    </div>
                  </div>
                  <div>
                    <h3 className="font-bold text-lg mb-2">Réponses Naturelles</h3>
                    <p className="text-gray-600">Une communication fluide qui respecte les codes culturels locaux.</p>
                  </div>
                </div>

                <div className="flex gap-4">
                  <div className="flex-shrink-0">
                    <div className="flex items-center justify-center h-12 w-12 rounded-xl bg-purple-100">
                      <span className="text-xl">🌍</span>
                    </div>
                  </div>
                  <div>
                    <h3 className="font-bold text-lg mb-2">Inclusion Totale</h3>
                    <p className="text-gray-600">Accessible à tous, sans barrière linguistique. Votre culture, notre priorité.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-black mb-4">Services Clés : Une Boutique Complète</h2>
            <p className="text-gray-500 text-lg">Tout ce dont vous avez besoin pour réussir en ligne.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            {/* Feature 1 */}
            <div className="bg-white p-8 rounded-3xl border border-gray-100 shadow-sm hover:shadow-xl transition-all hover:-translate-y-2">
              <div className="w-14 h-14 bg-green-100 rounded-2xl flex items-center justify-center text-3xl mb-6">🔍</div>
              <h3 className="text-xl font-bold mb-3">Recherche Intelligente</h3>
              <p className="text-gray-500">Moteur sémantique permettant aux clients de trouver instantanément leurs produits préférés.</p>
            </div>

            {/* Feature 2 */}
            <div className="bg-white p-8 rounded-3xl border border-gray-100 shadow-sm hover:shadow-xl transition-all hover:-translate-y-2">
              <div className="w-14 h-14 bg-blue-100 rounded-2xl flex items-center justify-center text-3xl mb-6">🛒</div>
              <h3 className="text-xl font-bold mb-3">Tunnel de Commande Sécurisé</h3>
              <p className="text-gray-500">Sélection, panier et confirmation d'achat directement dans l'interface WhatsApp.</p>
            </div>

            {/* Feature 3 */}
            <div className="bg-white p-8 rounded-3xl border border-gray-100 shadow-sm hover:shadow-xl transition-all hover:-translate-y-2">
              <div className="w-14 h-14 bg-purple-100 rounded-2xl flex items-center justify-center text-3xl mb-6">📊</div>
              <h3 className="text-xl font-bold mb-3">Suivi Automatisé</h3>
              <p className="text-gray-500">Réduction massive des demandes de support grâce au suivi de commande en temps réel.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Intelligence Émotionnelle */}
      <section className="py-20 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4">
          <div className="grid md:grid-cols-2 gap-12 items-center">
            <div>
              <h2 className="text-4xl md:text-5xl font-black mb-8 leading-tight">
                Intelligence<br />Émotionnelle
              </h2>
              <p className="text-lg text-gray-600 mb-8 leading-relaxed">
                Notre IA ne se contente pas de vendre. Elle comprend les émotions de vos clients et adapte sa stratégie en temps réel.
              </p>

              <div className="space-y-6">
                <div>
                  <h3 className="font-bold text-lg mb-2">Analyse de Sentiment</h3>
                  <p className="text-gray-600">Détection en temps réel de la frustration ou de l'urgence pour adapter le ton et prioriser les réponses.</p>
                </div>

                <div>
                  <h3 className="font-bold text-lg mb-2">Récupération de Paniers</h3>
                  <p className="text-gray-600">Relances automatiques et personnalisées basées sur la dernière émotion détectée pour maximiser les ventes.</p>
                </div>

                <div>
                  <h3 className="font-bold text-lg mb-2">Mémoire Client</h3>
                  <p className="text-gray-600">Apprentissage continu des préférences individuelles pour des recommandations de produits ultra-pertinentes.</p>
                </div>
              </div>
            </div>

            {/* Dashboard Preview */}
            <div className="relative rounded-3xl border-8 border-gray-100 shadow-2xl overflow-hidden bg-gray-50 aspect-video flex items-center justify-center">
              <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-indigo-500/20 to-purple-500/20">
                <span className="text-8xl opacity-30">📊</span>
              </div>
              <div className="relative z-10 text-center">
                <p className="text-gray-600 font-semibold text-lg">Dashboard Analytique</p>
                <p className="text-gray-400 text-sm">Sentiment Analysis & Performance Metrics</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Valeur Ajoutée */}
      <section className="py-20 bg-white">
        <div className="max-w-7xl mx-auto px-4">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-black mb-4">Valeur Ajoutée : Performance et Rentabilité</h2>
            <p className="text-gray-500 text-lg">Des résultats mesurables et rapides.</p>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            {/* Metric 1 */}
            <div className="bg-gradient-to-br from-indigo-50 to-indigo-100 p-8 rounded-3xl border border-indigo-200">
              <div className="text-5xl font-black text-indigo-600 mb-4">24/7</div>
              <h3 className="text-xl font-bold mb-3">Disponibilité Totale</h3>
              <p className="text-gray-700">Réponse instantanée en moins de 12 secondes, jour et nuit, sans interruption.</p>
            </div>

            {/* Metric 2 */}
            <div className="bg-gradient-to-br from-green-50 to-green-100 p-8 rounded-3xl border border-green-200">
              <div className="text-5xl font-black text-green-600 mb-4">+65%</div>
              <h3 className="text-xl font-bold mb-3">Augmentation du Taux de Conversion</h3>
              <p className="text-gray-700">Augmentation moyenne du taux de conversion sur WhatsApp Business.</p>
            </div>

            {/* Metric 3 */}
            <div className="bg-gradient-to-br from-purple-50 to-purple-100 p-8 rounded-3xl border border-purple-200">
              <div className="text-5xl font-black text-purple-600 mb-4">ROI Rapide</div>
              <h3 className="text-xl font-bold mb-3">Retour sur Investissement</h3>
              <p className="text-gray-700">Retour complet observé en seulement quelques mois d'utilisation.</p>
            </div>
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="py-20 bg-gray-50">
        <div className="max-w-5xl mx-auto px-4">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-black mb-4">Des tarifs simples et clairs.</h2>
            <p className="text-gray-500 text-lg">Choisissez le plan qui correspond à votre croissance.</p>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            <div className="border-2 border-gray-100 p-8 rounded-3xl hover:border-indigo-600 transition-all flex flex-col bg-white">
              <h3 className="text-xl font-bold mb-2">Trimestriel</h3>
              <p className="text-gray-500 text-sm mb-6 italic">Pour tester la puissance.</p>
              <div className="text-4xl font-black mb-8">99 DT <span className="text-sm font-normal text-gray-400">/ 3 mois</span></div>
              <ul className="space-y-4 mb-10 flex-1">
                <li className="flex items-center gap-2 text-sm">✅ 1 Boutique</li>
                <li className="flex items-center gap-2 text-sm">✅ IA Vision illimitée</li>
                <li className="flex items-center gap-2 text-sm">✅ Support WhatsApp</li>
              </ul>
              <Link to="/login" className="w-full bg-gray-100 text-gray-700 py-3 rounded-xl font-bold hover:bg-gray-200 text-center">Choisir</Link>
            </div>
            <div className="border-2 border-indigo-600 p-8 rounded-3xl relative shadow-2xl shadow-indigo-100 flex flex-col scale-105 bg-white">
              <div className="absolute -top-4 left-1/2 -translate-x-1/2 bg-indigo-600 text-white px-4 py-1 rounded-full text-xs font-bold">PLUS POPULAIRE</div>
              <h3 className="text-xl font-bold mb-2">Annuel</h3>
              <p className="text-gray-500 text-sm mb-6 italic">Le meilleur rapport qualité/prix.</p>
              <div className="text-4xl font-black mb-8">299 DT <span className="text-sm font-normal text-gray-400">/ an</span></div>
              <ul className="space-y-4 mb-10 flex-1">
                <li className="flex items-center gap-2 text-sm">✅ 1 Boutique</li>
                <li className="flex items-center gap-2 text-sm font-bold text-indigo-600">✅ 2 mois gratuits</li>
                <li className="flex items-center gap-2 text-sm">✅ Priorité IA</li>
                <li className="flex items-center gap-2 text-sm">✅ Dashboard Pro</li>
              </ul>
              <Link to="/login" className="w-full bg-indigo-600 text-white py-3 rounded-xl font-bold hover:bg-indigo-700 text-center">Démarrer</Link>
            </div>
            <div className="border-2 border-gray-100 p-8 rounded-3xl hover:border-indigo-600 transition-all flex flex-col bg-white">
              <h3 className="text-xl font-bold mb-2">Semestriel</h3>
              <p className="text-gray-500 text-sm mb-6 italic">L'équilibre parfait.</p>
              <div className="text-4xl font-black mb-8">179 DT <span className="text-sm font-normal text-gray-400">/ 6 mois</span></div>
              <ul className="space-y-4 mb-10 flex-1">
                <li className="flex items-center gap-2 text-sm">✅ 1 Boutique</li>
                <li className="flex items-center gap-2 text-sm">✅ IA Vision</li>
                <li className="flex items-center gap-2 text-sm">✅ Statistiques Avancées</li>
              </ul>
              <Link to="/login" className="w-full bg-gray-100 text-gray-700 py-3 rounded-xl font-bold hover:bg-gray-200 text-center">Choisir</Link>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Final */}
      <section className="py-20 bg-gradient-to-r from-indigo-600 to-purple-600">
        <div className="max-w-4xl mx-auto px-4 text-center">
          <h2 className="text-4xl md:text-5xl font-black text-white mb-6">Prêt à révolutionner votre e-commerce ?</h2>
          <p className="text-xl text-indigo-100 mb-10">Rejoignez les entrepreneurs tunisiens qui vendent déjà sur WhatsApp avec AutoCommerce.</p>
          <div className="flex flex-col sm:flex-row justify-center gap-4">
            <Link to="/login" className="bg-white text-indigo-600 px-8 py-4 rounded-2xl text-lg font-bold hover:bg-gray-100 shadow-xl transition-all">
              Démarrer maintenant
            </Link>
            <button className="bg-indigo-500/20 text-white border-2 border-white px-8 py-4 rounded-2xl text-lg font-bold hover:bg-indigo-500/30 transition-all">
              Contacter le support
            </button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 border-t border-gray-100 bg-white">
        <div className="max-w-7xl mx-auto px-4 text-center">
          <div className="flex items-center justify-center gap-2 mb-6">
            <span className="text-2xl">🛍️</span>
            <span className="text-lg font-bold">AutoCommerce V5</span>
          </div>
          <p className="text-gray-400 text-sm">© 2026 AutoCommerce Platform. Tous droits réservés.</p>
          <div className="mt-6 flex justify-center gap-6 text-sm text-gray-500">
             <a href="#" className="hover:text-indigo-600">Conditions</a>
             <a href="#" className="hover:text-indigo-600">Confidentialité</a>
             <a href="#" className="hover:text-indigo-600">Contact</a>
          </div>
          <div className="mt-8 pt-8 border-t border-gray-100">
            <p className="text-xs text-gray-400">Fait avec ❤️ en Tunisie pour le monde</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
