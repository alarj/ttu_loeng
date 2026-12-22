# Loengute MCP

## 1. Dokumendi päritolu

Koostaja: AI (OpenAI Codex), kasutaja kinnitatud MVP8 ülesande ja projekti olemasoleva avaliku jagamise, ZIP-allalaadimise ning slaidicache'i teostuse põhjal.

## 2. Toimimine

MCP (Model Context Protocol) annab AI-klientidele standardse read-only liidese aadressil `https://ttu-loeng.fun-o.eu/mcp`. Server on olemasoleva FastAPI rakenduse osa ega halda eraldi andmeid, sessiooniolekut ega cache'i. Brauseri HTML-navigeerimine sellele aadressile suunatakse `/public` lehele; MCP `POST`-päringuid ja sündmuste voo `GET`-päringuid ei suunata ümber.

Tööriist `list_public_lectures` loetleb kõik aktiivsed loengud, mille `LECTURE_PROCESSINGS.public_id` on väärtustatud. Kataloogipäring ei kontrolli uuesti töötluse olekut ega OCI artefakte, sest avaliku jagamise sisselülitamisel on valmis slaididega transkripti olemasolu juba kontrollitud. Nummerdatud loengud järjestatakse kursuse sees loomuliku loengunumbri järgi (`1`, `2`, `4`, `4.1`), nummerdamata loengud nende järel toimumisaja järgi. MCP tagastab ühe kuvapealkirja välja `title`; nummerdatud loengu väärtus on Markdowni loendimarkeriga segiajamise vältimiseks kujul `Loeng 4.1 — Pealkiri`. Algset numbriga algavat andmebaasipealkirja MCP vastuses ei avaldata. Tööriist `get_public_lecture` tagastab ühe avaliku loengu samad metaandmed.

## 3. Transkript ja ZIP

Tööriist `get_lecture_transcript(public_id)` tagastab vaike-slaidiversiooni Markdown-transkripti ja selles viidatud slaidipiltide failinimed. `get_lecture_slide(public_id, filename)` tagastab ühe nimetatud slaidi MCP pildisisuna. Sama Markdown on saadaval ressursina `lecture://{public_id}/transcript`. Kõik kolm lugemisteed kasutavad sama `SlideCache`-i nagu veebivaade: OCI-st laadimine ja `images.zip` lahtipakkimine toimub ainult cache miss'i korral.

MCP metaandmed sisaldavad olemasolevat avalikku ZIP-linki `/public/{public_id}/download`. ZIP koostatakse senise teenusekihi kaudu Markdownist ja selle viidatud slaidipiltidest; binaarset ZIP-i MCP vastusesse ei kodeerita. Avaliku jagamise väljalülitamine või loengu sulgemine eemaldab selle kataloogist ja muudab avaliku ressursi kättesaamatuks.

Anonüümne veebileht `/public` selgitab MCP ja sisselogitava veebiliidese kasutusotstarvet. MCP endpoint kuvatakse kopeeritava tekstina, mitte brauserilingina. Lehe tekstis olev link „siit“ avab modali, mis kuvab MCP-ga sama jagatud kataloogiloogika abil kursuste kaupa avalikud loengud ning iga loengu olemasoleva ZIP-allalaadimise.
