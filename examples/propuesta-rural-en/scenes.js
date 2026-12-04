// Click scripts for the slides that show the product. Every step is a real action in the app.
// apps.tel = Rosa's phone (producer) · apps.lap = the school kitchen's dashboard (buyer)
window.ESCENAS = {
  demo: {
    async preparar(apps) {
      apps.tel?.win.__app?.reset();
      apps.lap?.win.__app?.reset();
    },
    pasos: [
      // 1. Rosa publishes her offer; it appears on the school's dashboard
      async (apps, lam, H) => {
        await H.clic(lam, apps.tel, '#publicar');
        apps.lap.win.__app.render();
        await H.espera(350);
        H.rotulo(lam, apps.lap, '#oferta-rosa', { lado: 'der', ancho: 380, dx: 0,
          dato: 'Instantly', texto: "The school kitchen sees Rosa's offer, 9 km away" });
      },
      // 2. The school orders; the order reaches the phone
      async (apps, lam, H) => {
        await H.clic(lam, apps.lap, '#pedir');
        apps.tel.win.__app.render();
        await H.espera(500);
        H.rotulo(lam, apps.tel, '#pedido-nuevo', { lado: 'izq', ancho: 380,
          dato: 'New order', texto: '40 lettuces and 15 kg of tomatoes for Thursday' });
      },
      // 3. Rosa accepts; the school's local purchasing rises (reads the live number from the dashboard)
      async (apps, lam, H) => {
        await H.clic(lam, apps.tel, '#aceptar');
        apps.lap.win.__app.render();
        await H.espera(900);
        H.rotulo(lam, apps.lap, '#local', { lado: 'der', ancho: 360, dx: 0, vivo: 400,
          dato: el => el.querySelector('.pct').textContent, texto: "this month's local purchasing: crosses the 5% target" });
      },
      // 4. What Rosa sold direct this week (live number from the phone)
      async (apps, lam, H) => {
        H.rotulo(lam, apps.tel, '#ventas', { lado: 'izq', ancho: 380, vivo: 400,
          dato: el => el.querySelector('#ventas-cifra').textContent, texto: 'sold direct this week, no middleman truck' });
      },
    ],
  },
};
