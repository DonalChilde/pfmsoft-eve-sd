"""Generated SDE record converters."""

import json
from typing import cast

from . import models

_SPECS: dict[str, list[list[object]]] = json.loads(
    '{"AccountingEntryTypesRecord":[["accountingEntry'
    'TypeID",true,["integer"]],["description",false,['
    '"model","Localized"]],["internalName",true,["str'
    'ing"]],["journalMessage",false,["model","Localiz'
    'ed"]],["name",true,["model","Localized"]]],"Agen'
    'tTypesRecord":[["agentTypeID",true,["integer"]],'
    '["name",true,["string"]]],"AgentsInSpaceRecord":'
    '[["agentID",true,["integer"]],["dungeonID",true,'
    '["integer"]],["solarSystemID",true,["integer"]],'
    '["spawnPointID",true,["integer"]],["typeID",true'
    ',["integer"]]],"AncestriesRecord":[["ancestryID"'
    ',true,["integer"]],["bloodlineID",true,["integer'
    '"]],["charisma",true,["integer"]],["description"'
    ',false,["model","Localized"]],["iconID",false,["'
    'integer"]],["intelligence",true,["integer"]],["m'
    'emory",true,["integer"]],["name",false,["model",'
    '"Localized"]],["perception",true,["integer"]],["'
    'shortDescription",false,["string"]],["willpower"'
    ',true,["integer"]]],"AppliedProximityEffectsReco'
    'rd":[["dbuffs",false,["array",["model","appliedP'
    'roximityEffects_AppliedProximityEffectsDbuffs"]]'
    '],["delaySeconds",false,["integer"]],["radius",f'
    'alse,["integer"]],["typeID",true,["integer"]]],"'
    'ArchetypesRecord":[["archetypeID",true,["integer'
    '"]],["description",false,["model","Localized"]],'
    '["title",false,["model","Localized"]]],"Bloodlin'
    'esRecord":[["bloodlineID",true,["integer"]],["ch'
    'arisma",true,["integer"]],["corporationID",true,'
    '["integer"]],["description",false,["model","Loca'
    'lized"]],["iconID",false,["integer"]],["intellig'
    'ence",true,["integer"]],["memory",true,["integer'
    '"]],["name",true,["model","Localized"]],["percep'
    'tion",true,["integer"]],["raceID",true,["integer'
    '"]],["willpower",true,["integer"]]],"BlueprintsR'
    'ecord":[["activities",true,["model","blueprints_'
    'BlueprintsActivities"]],["blueprintTypeID",true,'
    '["integer"]],["maxProductionLimit",true,["intege'
    'r"]]],"CategoriesRecord":[["categoryID",true,["i'
    'nteger"]],["iconID",false,["integer"]],["name",t'
    'rue,["model","Localized"]],["published",true,["b'
    'oolean"]]],"CertificatesRecord":[["certificateID'
    '",true,["integer"]],["description",true,["model"'
    ',"Localized"]],["groupID",true,["integer"]],["na'
    'me",true,["model","Localized"]],["recommendedFor'
    '",false,["array",["integer"]]],["skillTypes",tru'
    'e,["array",["model","certificates_CertificatesSk'
    'illTypes"]]]],"ChangesRecord":[["comparedWith",t'
    'rue,["string"]],["tables",true,["array",["model"'
    ',"_changes_Table"]]]],"CharacterAttributesRecord'
    '":[["attributeID",true,["integer"]],["descriptio'
    'n",true,["string"]],["iconID",true,["integer"]],'
    '["name",true,["model","Localized"]],["notes",tru'
    'e,["string"]],["shortDescription",true,["string"'
    ']]],"CharacterTitlesRecord":[["name",true,["mode'
    'l","Localized"]],["titleID",true,["string"]]],"C'
    'loneGradesRecord":[["cloneGradeID",true,["intege'
    'r"]],["name",true,["string"]],["skills",true,["a'
    'rray",["model","cloneGrades_CloneGradesSkills"]]'
    ']],"CompressibleTypesRecord":[["compressedTypeID'
    '",true,["integer"]],["typeID",true,["integer"]]]'
    ',"ContrabandTypesRecord":[["factions",true,["arr'
    'ay",["model","contrabandTypes_ContrabandTypesFac'
    'tions"]]],["typeID",true,["integer"]]],"ControlT'
    'owerResourcesRecord":[["resources",true,["array"'
    ',["model","controlTowerResources_ControlTowerRes'
    'ourcesResources"]]],["typeID",true,["integer"]]]'
    ',"CorporationActivitiesRecord":[["activityID",tr'
    'ue,["integer"]],["name",true,["model","Localized'
    '"]]],"CorporationRoleGroupsRecord":[["appliesTo"'
    ',true,["string"]],["appliesToGrantable",true,["s'
    'tring"]],["isDivisional",true,["boolean"]],["isL'
    'ocational",true,["boolean"]],["name",true,["mode'
    'l","Localized"]],["roleGroupID",true,["integer"]'
    ']],"CorporationRolesRecord":[["description",fals'
    'e,["model","Localized"]],["name",true,["model","'
    'Localized"]],["roleGroupIDs",true,["array",["int'
    'eger"]]],["roleID",true,["integer"]],["shortName'
    '",true,["string"]]],"DbuffCollectionsRecord":[["'
    'aggregateMode",true,["string"]],["dbuffCollectio'
    'nID",true,["integer"]],["developerDescription",t'
    'rue,["string"]],["displayName",false,["model","L'
    'ocalized"]],["itemModifiers",true,["array",["mod'
    'el","dbuffCollections_DbuffCollectionsItemModifi'
    'ers"]]],["locationGroupModifiers",true,["array",'
    '["model","dbuffCollections_DbuffCollectionsLocat'
    'ionGroupModifiers"]]],["locationModifiers",true,'
    '["array",["model","dbuffCollections_DbuffCollect'
    'ionsLocationModifiers"]]],["locationRequiredSkil'
    'lModifiers",true,["array",["model","dbuffCollect'
    "ions_DbuffCollectionsLocationRequiredSkillModifi"
    'ers"]]],["operationName",true,["string"]],["show'
    'OutputValueInUI",true,["string"]]],"DogmaAttribu'
    'teCategoriesRecord":[["categoryID",true,["intege'
    'r"]],["description",false,["string"]],["name",tr'
    'ue,["string"]]],"DogmaAttributesRecord":[["attri'
    'buteCategoryID",false,["integer"]],["attributeID'
    '",true,["integer"]],["chargeRechargeTimeID",fals'
    'e,["integer"]],["dataType",true,["enum","dogmaAt'
    'tributes_DataType"]],["defaultValue",true,["numb'
    'er"]],["description",false,["string"]],["display'
    'Name",false,["model","Localized"]],["displayWhen'
    'Zero",false,["boolean"]],["highIsGood",true,["bo'
    'olean"]],["iconID",false,["integer"]],["maxAttri'
    'buteID",false,["integer"]],["minAttributeID",fal'
    'se,["integer"]],["name",true,["string"]],["publi'
    'shed",true,["boolean"]],["stackable",true,["bool'
    'ean"]],["tooltipDescription",false,["model","Loc'
    'alized"]],["tooltipTitle",false,["model","Locali'
    'zed"]],["unitID",false,["integer"]]],"DogmaEffec'
    'tsRecord":[["description",false,["model","Locali'
    'zed"]],["disallowAutoRepeat",true,["boolean"]],['
    '"dischargeAttributeID",false,["integer"]],["disp'
    'layName",false,["model","Localized"]],["distribu'
    'tion",false,["enum","dogmaEffects_Distribution"]'
    '],["durationAttributeID",false,["integer"]],["ef'
    'fectCategoryID",true,["enum","dogmaEffects_Effec'
    'tCategoryID"]],["effectID",true,["integer"]],["e'
    'lectronicChance",true,["boolean"]],["falloffAttr'
    'ibuteID",false,["integer"]],["fittingUsageChance'
    'AttributeID",false,["integer"]],["guid",false,["'
    'string"]],["iconID",false,["integer"]],["isAssis'
    'tance",true,["boolean"]],["isOffensive",true,["b'
    'oolean"]],["isWarpSafe",true,["boolean"]],["modi'
    'fierInfo",false,["array",["model","dogmaEffects_'
    'DogmaEffectsModifierInfo"]]],["name",true,["stri'
    'ng"]],["npcActivationChanceAttributeID",false,["'
    'integer"]],["npcUsageChanceAttributeID",false,["'
    'integer"]],["propulsionChance",true,["boolean"]]'
    ',["published",true,["boolean"]],["rangeAttribute'
    'ID",false,["integer"]],["rangeChance",true,["boo'
    'lean"]],["resistanceAttributeID",false,["integer'
    '"]],["trackingSpeedAttributeID",false,["integer"'
    ']]],"DogmaUnitsRecord":[["description",false,["m'
    'odel","Localized"]],["displayName",false,["model'
    '","Localized"]],["name",true,["string"]],["unitI'
    'D",true,["integer"]]],"DungeonsRecord":[["allowe'
    'dShipsList",true,["array",["integer"]]],["archet'
    'ypeID",true,["integer"]],["description",false,["'
    'model","Localized"]],["dungeonID",true,["integer'
    '"]],["factionID",false,["integer"]],["gameplayDe'
    'scription",false,["model","Localized"]],["name",'
    'true,["model","Localized"]]],"DynamicItemAttribu'
    'tesRecord":[["attributeIDs",true,["array",["mode'
    'l","dynamicItemAttributes_DynamicItemAttributesA'
    'ttributeIDs"]]],["inputOutputMapping",true,["arr'
    'ay",["model","dynamicItemAttributes_DynamicItemA'
    'ttributesInputOutputMapping"]]],["typeID",true,['
    '"integer"]]],"EpicArcsRecord":[["arcRestartInter'
    'val",true,["integer"]],["epicArcID",true,["integ'
    'er"]],["factionID",false,["integer"]],["iconID",'
    'false,["integer"]],["missions",true,["array",["m'
    'odel","epicArcs_EpicArcsMissions"]]],["name",tru'
    'e,["model","Localized"]]],"ExpertSystemsRecord":'
    '[["associatedShipTypes",false,["array",["integer'
    '"]]],["durationDays",true,["integer"]],["hidden"'
    ',true,["boolean"]],["internalName",true,["string'
    '"]],["retired",true,["boolean"]],["skillsGranted'
    '",true,["array",["model","expertSystems_ExpertSy'
    'stemsSkillsGranted"]]],["typeID",true,["integer"'
    ']]],"FactionsRecord":[["corporationID",false,["i'
    'nteger"]],["description",false,["model","Localiz'
    'ed"]],["factionID",true,["integer"]],["flatLogo"'
    ',false,["string"]],["flatLogoWithName",false,["s'
    'tring"]],["iconID",true,["integer"]],["memberRac'
    'es",true,["array",["integer"]]],["militiaCorpora'
    'tionID",false,["integer"]],["name",true,["model"'
    ',"Localized"]],["shortDescription",false,["model'
    '","Localized"]],["sizeFactor",true,["number"]],['
    '"solarSystemID",true,["integer"]],["uniqueName",'
    'true,["boolean"]]],"FighterAbilitiesByTypeRecord'
    '":[["abilitySlot0",true,["model","fighterAbiliti'
    'esByType_FighterAbilitiesByTypeAbilitySlot0"]],['
    '"abilitySlot1",true,["model","fighterAbilitiesBy'
    'Type_FighterAbilitiesByTypeAbilitySlot1"]],["abi'
    'litySlot2",false,["model","fighterAbilitiesByTyp'
    'e_FighterAbilitiesByTypeAbilitySlot2"]],["typeID'
    '",true,["integer"]]],"FighterAbilitiesRecord":[['
    '"disallowInHighSec",true,["boolean"]],["disallow'
    'InLowSec",true,["boolean"]],["displayName",true,'
    '["model","Localized"]],["fighterAbilityID",true,'
    '["integer"]],["iconID",true,["integer"]],["targe'
    'tMode",true,["string"]],["tooltipText",false,["m'
    'odel","Localized"]],["turretGraphicID",false,["i'
    'nteger"]]],"FreelanceJobSchemasRecord":[["major"'
    ',true,["integer"]],["schemas",true,["array",["mo'
    'del","freelanceJobSchemas_Schema"]]]],"GraphicMa'
    'terialSetsRecord":[["colorHull",false,["model","'
    'graphicMaterialSets_Color"]],["colorPrimary",fal'
    'se,["model","graphicMaterialSets_Color"]],["colo'
    'rSecondary",false,["model","graphicMaterialSets_'
    'Color"]],["colorWindow",false,["model","graphicM'
    'aterialSets_Color"]],["custommaterial1",false,["'
    'string"]],["custommaterial2",false,["string"]],['
    '"description",false,["string"]],["material1",fal'
    'se,["string"]],["material2",false,["string"]],["'
    'material3",false,["string"]],["material4",false,'
    '["string"]],["materialSetID",true,["integer"]],['
    '"resPathInsert",false,["string"]],["sofFactionNa'
    'me",false,["string"]],["sofPatternName",false,["'
    'string"]],["sofRaceHint",false,["string"]]],"Gra'
    'phicsRecord":[["graphicFile",false,["string"]],['
    '"graphicID",true,["integer"]],["iconFolder",fals'
    'e,["string"]],["sofFactionName",false,["string"]'
    '],["sofHullName",false,["string"]],["sofLayout",'
    'false,["array",["string"]]],["sofMaterialSetID",'
    'false,["integer"]],["sofRaceName",false,["string'
    '"]]],"GroupsRecord":[["anchorable",false,["boole'
    'an"]],["anchored",false,["boolean"]],["categoryI'
    'D",true,["integer"]],["fittableNonSingleton",fal'
    'se,["boolean"]],["groupID",true,["integer"]],["i'
    'conID",false,["integer"]],["name",true,["model",'
    '"Localized"]],["published",false,["boolean"]],["'
    'useBasePrice",false,["boolean"]]],"IconsRecord":'
    '[["iconFile",false,["string"]],["iconID",true,["'
    'integer"]]],"IndustryActivitiesRecord":[["activi'
    'tyID",true,["integer"]],["description",true,["st'
    'ring"]],["name",true,["string"]]],"IndustryAssem'
    'blyLinesRecord":[["activityID",true,["integer"]]'
    ',["assemblyLineID",true,["integer"]],["baseCostM'
    'ultiplier",false,["number"]],["baseMaterialMulti'
    'plier",true,["number"]],["baseTimeMultiplier",tr'
    'ue,["number"]],["description",false,["string"]],'
    '["detailsPerCategory",true,["array",["model","in'
    "dustryAssemblyLines_IndustryAssemblyLinesDetails"
    'PerCategory"]]],["detailsPerGroup",true,["array"'
    ',["model","industryAssemblyLines_IndustryAssembl'
    'yLinesDetailsPerGroup"]]],["detailsPerTypeList",'
    'false,["array",["model","industryAssemblyLines_I'
    'ndustryAssemblyLinesDetailsPerTypeList"]]],["nam'
    'e",true,["string"]]],"IndustryInstallationTypesR'
    'ecord":[["assemblyLines",true,["array",["model",'
    '"industryInstallationTypes_IndustryInstallationT'
    'ypesAssemblyLines"]]],["typeID",true,["integer"]'
    ']],"IndustryModifierSourcesRecord":[["copying",f'
    'alse,["model","industryModifierSources_Activity"'
    ']],["invention",false,["model","industryModifier'
    'Sources_Activity"]],["manufacturing",false,["mod'
    'el","industryModifierSources_ManufacturingActivi'
    'ty"]],["reaction",false,["model","industryModifi'
    'erSources_ReactionActivity"]],["researchMaterial'
    '",false,["model","industryModifierSources_Activi'
    'ty"]],["researchTime",false,["model","industryMo'
    'difierSources_Activity"]],["typeID",true,["integ'
    'er"]]],"IndustryTargetFiltersRecord":[["category'
    'IDs",true,["array",["integer"]]],["groupIDs",tru'
    'e,["array",["integer"]]],["name",true,["string"]'
    '],["targetFilterID",true,["integer"]]],"Issuer":'
    '[["allianceID",false,["integer"]],["characterID"'
    ',false,["integer"]],["corporationID",false,["int'
    'eger"]],["factionID",false,["integer"]]],"Landma'
    'rksRecord":[["description",true,["model","Locali'
    'zed"]],["iconID",false,["integer"]],["landmarkID'
    '",true,["integer"]],["locationID",false,["intege'
    'r"]],["name",true,["model","Localized"]],["posit'
    'ion",true,["model","landmarks_LandmarksPosition"'
    ']]],"LinkWithShipRecord":[["applyPvpFlag",false,'
    '["boolean"]],["canRelink",false,["boolean"]],["c'
    'haracterEnergyCost",false,["number"]],["dbuffPos'
    'tLinkDuration",false,["integer"]],["dbuffs",fals'
    'e,["array",["model","linkWithShip_LinkWithShipDb'
    'uffs"]]],["generateCynoInhibitor",false,["boolea'
    'n"]],["keepDbuffDurationOnLinkBreak",false,["boo'
    'lean"]],["linkDuration",false,["integer"]],["lin'
    'kEffectGraphicIDOverride",false,["integer"]],["l'
    'inkableShipTypeListID",false,["integer"]],["maxL'
    'inkRange",false,["integer"]],["omegaOnly",false,'
    '["boolean"]],["solarsystemInterferenceCost",fals'
    'e,["number"]],["typeID",true,["integer"]]],"Loca'
    'lized":[["de",false,["string"]],["en",true,["str'
    'ing"]],["es",false,["string"]],["fr",false,["str'
    'ing"]],["ja",false,["string"]],["ko",false,["str'
    'ing"]],["ru",false,["string"]],["zh",false,["str'
    'ing"]]],"MapAsteroidBeltsRecord":[["asteroidBelt'
    'ID",true,["integer"]],["celestialIndex",true,["i'
    'nteger"]],["orbitID",true,["integer"]],["orbitIn'
    'dex",true,["integer"]],["position",true,["model"'
    ',"mapAsteroidBelts_MapAsteroidBeltsPosition"]],['
    '"radius",false,["number"]],["solarSystemID",true'
    ',["integer"]],["statistics",false,["model","mapA'
    'steroidBelts_MapAsteroidBeltsStatistics"]],["typ'
    'eID",true,["integer"]],["uniqueName",false,["mod'
    'el","Localized"]]],"MapConstellationsRecord":[["'
    'constellationID",true,["integer"]],["factionID",'
    'false,["integer"]],["name",true,["model","Locali'
    'zed"]],["position",true,["model","mapConstellati'
    'ons_MapConstellationsPosition"]],["regionID",tru'
    'e,["integer"]],["solarSystemIDs",true,["array",['
    '"integer"]]],["wormholeClassID",false,["integer"'
    ']]],"MapMoonsRecord":[["attributes",true,["model'
    '","mapMoons_MapMoonsAttributes"]],["celestialInd'
    'ex",true,["integer"]],["moonID",true,["integer"]'
    '],["npcStationIDs",false,["array",["integer"]]],'
    '["orbitID",true,["integer"]],["orbitIndex",true,'
    '["integer"]],["position",true,["model","mapMoons'
    '_MapMoonsPosition"]],["radius",true,["number"]],'
    '["solarSystemID",true,["integer"]],["statistics"'
    ',false,["model","mapMoons_MapMoonsStatistics"]],'
    '["typeID",true,["integer"]],["uniqueName",false,'
    '["model","Localized"]]],"MapPlanetsRecord":[["as'
    'teroidBeltIDs",false,["array",["integer"]]],["at'
    'tributes",true,["model","mapPlanets_MapPlanetsAt'
    'tributes"]],["celestialIndex",true,["integer"]],'
    '["moonIDs",false,["array",["integer"]]],["npcSta'
    'tionIDs",false,["array",["integer"]]],["orbitID"'
    ',true,["integer"]],["planetID",true,["integer"]]'
    ',["position",true,["model","mapPlanets_MapPlanet'
    'sPosition"]],["radius",true,["integer"]],["solar'
    'SystemID",true,["integer"]],["statistics",true,['
    '"model","mapPlanets_MapPlanetsStatistics"]],["ty'
    'peID",true,["integer"]],["uniqueName",false,["mo'
    'del","Localized"]]],"MapRegionsRecord":[["conste'
    'llationIDs",true,["array",["integer"]]],["descri'
    'ption",false,["model","Localized"]],["factionID"'
    ',false,["integer"]],["name",true,["model","Local'
    'ized"]],["nebulaID",true,["integer"]],["position'
    '",true,["model","mapRegions_MapRegionsPosition"]'
    '],["regionID",true,["integer"]],["wormholeClassI'
    'D",false,["integer"]]],"MapSecondarySunsRecord":'
    '[["effectBeaconTypeID",true,["integer"]],["posit'
    'ion",true,["model","mapSecondarySuns_MapSecondar'
    'ySunsPosition"]],["solarSystemID",true,["integer'
    '"]],["sunID",true,["integer"]],["typeID",true,["'
    'integer"]]],"MapSolarSystemsRecord":[["border",f'
    'alse,["boolean"]],["constellationID",true,["inte'
    'ger"]],["corridor",false,["boolean"]],["disallow'
    'edAnchorCategories",false,["array",["integer"]]]'
    ',["disallowedAnchorGroups",false,["array",["inte'
    'ger"]]],["factionID",false,["integer"]],["fringe'
    '",false,["boolean"]],["hub",false,["boolean"]],['
    '"international",false,["boolean"]],["luminosity"'
    ',false,["number"]],["name",true,["model","Locali'
    'zed"]],["planetIDs",true,["array",["integer"]]],'
    '["position",true,["model","mapSolarSystems_MapSo'
    'larSystemsPosition"]],["position2D",false,["mode'
    'l","mapSolarSystems_MapSolarSystemsPosition2D"]]'
    ',["radius",true,["number"]],["regionID",true,["i'
    'nteger"]],["regional",false,["boolean"]],["secur'
    'ityClass",false,["string"]],["securityStatus",tr'
    'ue,["number"]],["solarSystemID",true,["integer"]'
    '],["starID",false,["integer"]],["stargateIDs",tr'
    'ue,["array",["integer"]]],["visualEffect",false,'
    '["string"]],["wormholeClassID",false,["integer"]'
    ']],"MapStargatesRecord":[["destination",true,["m'
    'odel","mapStargates_MapStargatesDestination"]],['
    '"position",true,["model","mapStargates_MapStarga'
    'tesPosition"]],["solarSystemID",true,["integer"]'
    '],["stargateID",true,["integer"]],["typeID",true'
    ',["integer"]]],"MapStarsRecord":[["radius",true,'
    '["integer"]],["solarSystemID",true,["integer"]],'
    '["starID",true,["integer"]],["statistics",false,'
    '["model","mapStars_MapStarsStatistics"]],["typeI'
    'D",true,["integer"]]],"MarketGroupsRecord":[["de'
    'scription",false,["model","Localized"]],["hasTyp'
    'es",true,["boolean"]],["iconID",false,["integer"'
    ']],["marketGroupID",true,["integer"]],["name",tr'
    'ue,["model","Localized"]],["parentGroupID",false'
    ',["integer"]]],"MasteriesRecord":[["levels",true'
    ',["array",["model","masteries_MasteriesLevels"]]'
    '],["typeID",true,["integer"]]],"MercenaryTactica'
    'lOperationsRecord":[["anarchyImpact",true,["inte'
    'ger"]],["description",true,["model","Localized"]'
    '],["developmentImpact",true,["integer"]],["dunge'
    'onID",true,["integer"]],["infomorphBonus",true,['
    '"integer"]],["name",true,["model","Localized"]]]'
    ',"MetaGroupsRecord":[["color",false,["model","me'
    'taGroups_MetaGroupsColor"]],["description",false'
    ',["model","Localized"]],["iconID",false,["intege'
    'r"]],["iconSuffix",false,["string"]],["metaGroup'
    'ID",true,["integer"]],["name",true,["model","Loc'
    'alized"]]],"MetenoxMoonDrillRecord":[["miningCyc'
    'leTime",false,["integer"]],["miningEfficiency",f'
    'alse,["number"]],["reagentsConsumedPerCycle",fal'
    'se,["integer"]],["typeID",true,["integer"]]],"Mi'
    'litaryCampaignObjectivesRecord":[["annotations",'
    'true,["model","militaryCampaignObjectives_Annota'
    'tions"]],["campaignID",true,["string"]],["career'
    'Path",true,["string"]],["contentTags",true,["arr'
    'ay",["string"]]],["contributionMethodConfigurati'
    'on",true,["model","militaryCampaignObjectives_Co'
    'nfiguration"]],["issuer",true,["model","Issuer"]'
    '],["maxProgressPerParticipant",true,["integer"]]'
    ',["objectiveID",true,["string"]],["presentingCha'
    'racterID",true,["integer"]],["rewards",true,["mo'
    'del","militaryCampaignObjectives_Rewards"]],["su'
    'btitle",true,["model","Localized"]],["targetProg'
    'ress",true,["integer"]],["title",true,["model","'
    'Localized"]]],"MilitaryCampaignsRecord":[["annot'
    'ations",true,["model","militaryCampaigns_Annotat'
    'ions"]],["campaignID",true,["string"]],["issuer"'
    ',true,["model","Issuer"]],["subtitle",true,["mod'
    'el","Localized"]],["targetProgress",true,["integ'
    'er"]],["title",true,["model","Localized"]]],"Mis'
    'sionsRecord":[["agentTypeID",false,["integer"]],'
    '["corporationID",false,["integer"]],["courierMis'
    'sion",false,["model","missions_MissionsCourierMi'
    'ssion"]],["expirationTime",false,["integer"]],["'
    'extraStandings",false,["array",["model","mission'
    's_MissionsExtraStandings"]]],["factionID",false,'
    '["integer"]],["hasStandingRewards",false,["boole'
    'an"]],["initialAgentGiftQuantity",false,["intege'
    'r"]],["initialAgentGiftTypeID",false,["integer"]'
    '],["killMission",false,["model","missions_Missio'
    'nsKillMission"]],["messages",false,["array",["mo'
    'del","missions_MissionsMessages"]]],["missionID"'
    ',true,["integer"]],["missionRewards",false,["mod'
    'el","missions_MissionsMissionRewards"]],["name",'
    'true,["model","Localized"]]],"NotificationTypesR'
    'ecord":[["displayName",false,["model","Localized'
    '"]],["internalName",true,["string"]],["notificat'
    'ionTypeID",true,["integer"]]],"NpcCharactersReco'
    'rd":[["agent",false,["model","npcCharacters_NpcC'
    'haractersAgent"]],["ancestryID",false,["integer"'
    ']],["bloodlineID",true,["integer"]],["careerID",'
    'false,["integer"]],["ceo",true,["boolean"]],["ch'
    'aracterID",true,["integer"]],["corporationID",tr'
    'ue,["integer"]],["description",false,["string"]]'
    ',["gender",true,["boolean"]],["locationID",false'
    ',["integer"]],["name",true,["model","Localized"]'
    '],["raceID",true,["integer"]],["schoolID",false,'
    '["integer"]],["skills",false,["array",["model","'
    'npcCharacters_NpcCharactersSkills"]]],["speciali'
    'tyID",false,["integer"]],["startDate",false,["st'
    'ring"]],["uniqueName",true,["boolean"]]],"NpcCor'
    'porationDivisionsRecord":[["description",false,['
    '"model","Localized"]],["displayName",false,["str'
    'ing"]],["divisionID",true,["integer"]],["interna'
    'lName",true,["string"]],["leaderTypeName",true,['
    '"model","Localized"]],["name",true,["model","Loc'
    'alized"]]],"NpcCorporationsRecord":[["allowedMem'
    'berRaces",false,["array",["integer"]]],["ceoID",'
    'false,["integer"]],["corporationID",true,["integ'
    'er"]],["corporationTrades",false,["array",["mode'
    'l","npcCorporations_NpcCorporationsCorporationTr'
    'ades"]]],["deleted",true,["boolean"]],["descript'
    'ion",false,["model","Localized"]],["divisions",f'
    'alse,["array",["model","npcCorporations_NpcCorpo'
    'rationsDivisions"]]],["enemyID",false,["integer"'
    ']],["exchangeRates",false,["array",["model","npc'
    'Corporations_NpcCorporationsExchangeRates"]]],["'
    'extent",true,["literal"]],["factionID",false,["i'
    'nteger"]],["friendID",false,["integer"]],["hasPl'
    'ayerPersonnelManager",true,["boolean"]],["iconID'
    '",false,["integer"]],["initialPrice",true,["inte'
    'ger"]],["investors",false,["array",["model","npc'
    'Corporations_NpcCorporationsInvestors"]]],["lpOf'
    'ferTables",false,["array",["integer"]]],["mainAc'
    'tivityID",false,["integer"]],["memberLimit",true'
    ',["integer"]],["minSecurity",true,["number"]],["'
    'minimumJoinStanding",true,["integer"]],["name",t'
    'rue,["model","Localized"]],["raceID",false,["int'
    'eger"]],["secondaryActivityID",false,["integer"]'
    '],["sendCharTerminationMessage",true,["boolean"]'
    '],["shares",true,["integer"]],["size",true,["lit'
    'eral"]],["sizeFactor",false,["number"]],["solarS'
    'ystemID",false,["integer"]],["stationID",false,['
    '"integer"]],["taxRate",true,["number"]],["ticker'
    'Name",true,["string"]],["uniqueName",true,["bool'
    'ean"]]],"NpcStationsRecord":[["celestialIndex",f'
    'alse,["integer"]],["operationID",true,["integer"'
    ']],["orbitID",true,["integer"]],["orbitIndex",fa'
    'lse,["integer"]],["ownerID",true,["integer"]],["'
    'position",true,["model","npcStations_Position"]]'
    ',["reprocessingEfficiency",true,["number"]],["re'
    'processingHangarFlag",true,["integer"]],["reproc'
    'essingStationsTake",true,["number"]],["solarSyst'
    'emID",true,["integer"]],["stationID",true,["inte'
    'ger"]],["typeID",true,["integer"]],["useOperatio'
    'nName",true,["boolean"]]],"PlanetResourcesRecord'
    '":[["celestialID",true,["integer"]],["power",tru'
    'e,["integer"]],["reagent",false,["model","planet'
    'Resources_Reagent"]],["workforce",false,["intege'
    'r"]]],"PlanetSchematicsRecord":[["cycleTime",tru'
    'e,["integer"]],["name",true,["model","Localized"'
    ']],["pins",true,["array",["integer"]]],["schemat'
    'icID",true,["integer"]],["types",true,["array",['
    '"model","planetSchematics_PlanetSchematicsTypes"'
    ']]]],"ProximityTrapRecord":[["dbuffDuration",fal'
    'se,["integer"]],["dbuffs",false,["array",["model'
    '","proximityTrap_ProximityTrapDbuffs"]]],["force'
    'DecloakDuration",false,["integer"]],["resetDelay'
    '",false,["integer"]],["showPerimeterLights",fals'
    'e,["boolean"]],["triggerDelay",false,["integer"]'
    '],["triggerFilterTypeListID",false,["integer"]],'
    '["triggerRange",false,["integer"]],["typeID",tru'
    'e,["integer"]]],"RacesRecord":[["description",fa'
    'lse,["model","Localized"]],["iconID",false,["int'
    'eger"]],["name",true,["model","Localized"]],["ra'
    'ceID",true,["integer"]],["shipTypeID",false,["in'
    'teger"]],["skills",false,["array",["model","race'
    's_RacesSkills"]]]],"SchemaChangelogRecord":[["af'
    'terBuildNumber",true,["integer"]],["date",true,['
    '"string"]],["tables",true,["array",["model","_sc'
    'hemaChangelog_ChangedTable"]]]],"SchoolMapRecord'
    '":[["schoolID",true,["integer"]],["schoolMapID",'
    'true,["integer"]],["solarSystemID",true,["intege'
    'r"]]],"SchoolsRecord":[["careerAgents",false,["a'
    'rray",["integer"]]],["careerID",true,["integer"]'
    '],["characterDescription",false,["model","Locali'
    'zed"]],["corporationID",true,["integer"]],["desc'
    'ription",false,["model","Localized"]],["iconID",'
    'false,["integer"]],["isStarterSpaceSchool",false'
    ',["boolean"]],["name",true,["model","Localized"]'
    '],["raceID",true,["integer"]],["schoolID",true,['
    '"integer"]],["startingStations",false,["array",['
    '"integer"]]],["title",false,["model","Localized"'
    ']]],"SdeRecord":[["buildNumber",true,["integer"]'
    '],["key",true,["string"]],["releaseDate",true,["'
    'string"]]],"ShipTreeElementsRecord":[["descripti'
    'on",true,["model","Localized"]],["elementID",tru'
    'e,["integer"]],["icon",true,["string"]],["name",'
    'true,["model","Localized"]]],"ShipTreeFactionsRe'
    'cord":[["description",true,["model","Localized"]'
    '],["elements",true,["array",["model","shipTreeFa'
    'ctions_ShipTreeFactionsElements"]]],["factionID"'
    ',true,["integer"]],["icon",true,["string"]]],"Sh'
    'ipTreeGroupsRecord":[["description",false,["mode'
    'l","Localized"]],["elements",true,["array",["mod'
    'el","shipTreeGroups_ShipTreeGroupsElements"]]],['
    '"groupID",true,["integer"]],["icon",true,["strin'
    'g"]],["iconLarge",true,["string"]],["iconSmall",'
    'true,["string"]],["iconSmallNPC",true,["string"]'
    '],["name",true,["model","Localized"]],["preReqSk'
    'ills",true,["array",["model","shipTreeGroups_Shi'
    'pTreeGroupsPreReqSkills"]]]],"SkillPlansRecord":'
    '[["careerPathID",false,["integer"]],["descriptio'
    'n",false,["model","Localized"]],["factionID",fal'
    'se,["integer"]],["internalName",false,["string"]'
    '],["milestones",false,["array",["model","skillPl'
    'ans_SkillPlansMilestones"]]],["name",false,["mod'
    'el","Localized"]],["npcCorporationDivision",fals'
    'e,["integer"]],["skillPlanID",true,["integer"]],'
    '["skillRequirements",true,["array",["model","ski'
    'llPlans_SkillPlansSkillRequirements"]]]],"SkinLi'
    'censesRecord":[["duration",true,["integer"]],["i'
    'sSingleUse",false,["boolean"]],["licenseTypeID",'
    'true,["integer"]],["skinID",true,["integer"]]],"'
    'SkinMaterialsRecord":[["displayName",false,["mod'
    'el","Localized"]],["materialSetID",true,["intege'
    'r"]],["skinMaterialID",true,["integer"]]],"Skinr'
    'ComponentCategoriesRecord":[["categoryID",true,['
    '"integer"]],["name",true,["string"]]],"SkinrComp'
    'onentPointValuesRecord":[["categoryID",true,["in'
    'teger"]],["rarities",true,["array",["model","ski'
    "nrComponentPointValues_SkinrComponentPointValues"
    'Rarities"]]]],"SkinrComponentRaritiesRecord":[["'
    'name",true,["model","Localized"]],["rank",true,['
    '"integer"]],["rarityID",true,["integer"]]],"Skin'
    'rComponentsRecord":[["associatedTypeIds",true,["'
    'array",["model","skinrComponents_SkinrComponents'
    'AssociatedTypeIDs"]]],["category",true,["integer'
    '"]],["componentID",true,["integer"]],["finish",t'
    'rue,["literal"]],["iconFile",true,["string"]],["'
    'name",true,["model","Localized"]],["projectionTy'
    'peU",true,["string"]],["projectionTypeV",true,["'
    'string"]],["published",false,["boolean"]],["rari'
    'ty",true,["integer"]],["resourceFile",true,["str'
    'ing"]],["sequenceBinder",true,["model","skinrCom'
    'ponents_SkinrComponentsSequenceBinder"]]],"Skinr'
    'SlotCategoriesRecord":[["categoryID",true,["inte'
    'ger"]],["name",true,["string"]]],"SkinrSlotConfi'
    'gurationsRecord":[["allowAllShips",false,["boole'
    'an"]],["config",true,["array",["integer"]]],["id'
    '",true,["integer"]],["name",true,["string"]],["p'
    'riority",true,["integer"]],["ships",false,["arra'
    'y",["integer"]]]],"SkinrSlotNamesRecord":[["id",'
    'true,["integer"]],["name",true,["string"]]],"Ski'
    'nrSlotsRecord":[["allowedDesignComponentCategori'
    'es",true,["array",["integer"]]],["category",true'
    ',["integer"]],["name",true,["model","Localized"]'
    '],["slotID",true,["integer"]]],"SkinrSlotsToMate'
    'rialsRecord":[["factionID",true,["integer"]],["s'
    'lots",true,["array",["model","skinrSlotsToMateri'
    'als_SkinrSlotsToMaterialsSlots"]]]],"SkinrTierTh'
    'resholdsRecord":[["infoBubbleGroupID",true,["int'
    'eger"]],["tiers",true,["array",["model","skinrTi'
    'erThresholds_SkinrTierThresholdsTiers"]]]],"Skin'
    'sRecord":[["allowCCPDevs",true,["boolean"]],["in'
    'ternalName",true,["string"]],["isStructureSkin",'
    'false,["boolean"]],["skinID",true,["integer"]],['
    '"skinMaterialID",true,["integer"]],["types",true'
    ',["array",["integer"]]],["visibleSerenity",true,'
    '["boolean"]],["visibleTranquility",true,["boolea'
    'n"]]],"SovereigntyUpgradesRecord":[["fuel",false'
    ',["model","sovereigntyUpgrades_SovereigntyUpgrad'
    'esFuel"]],["mutually_exclusive_group",true,["str'
    'ing"]],["power_allocation",true,["integer"]],["p'
    'ower_production",true,["integer"]],["typeID",tru'
    'e,["integer"]],["workforce_allocation",true,["in'
    'teger"]],["workforce_production",true,["integer"'
    ']]],"StationOperationsRecord":[["activityID",tru'
    'e,["integer"]],["border",true,["number"]],["corr'
    'idor",true,["number"]],["description",false,["mo'
    'del","Localized"]],["fringe",true,["number"]],["'
    'hub",true,["number"]],["manufacturingFactor",tru'
    'e,["number"]],["operationID",true,["integer"]],['
    '"operationName",true,["model","Localized"]],["ra'
    'tio",true,["number"]],["researchFactor",true,["n'
    'umber"]],["services",true,["array",["integer"]]]'
    ',["stationTypes",false,["array",["model","statio'
    'nOperations_StationOperationsStationTypes"]]]],"'
    'StationServicesRecord":[["description",false,["m'
    'odel","Localized"]],["serviceID",true,["integer"'
    ']],["serviceName",true,["model","Localized"]]],"'
    'StationStandingsRestrictionsRecord":[["id",true,'
    '["integer"]],["services",true,["array",["model",'
    '"stationStandingsRestrictions_StationStandingsRe'
    'strictionsServices"]]]],"SystemDbuffEmittersReco'
    'rd":[["dbuffs",false,["array",["model","systemDb'
    'uffEmitters_SystemDbuffEmittersDbuffs"]]],["dura'
    'tion",false,["integer"]],["excludeProtected",fal'
    'se,["boolean"]],["interval",false,["integer"]],['
    '"typeID",true,["integer"]]],"SystemWideEffectsRe'
    'cord":[["dbuffs",false,["array",["model","system'
    'WideEffects_SystemWideEffectsDbuffs"]]],["eligib'
    'leTypeListID",false,["integer"]],["environmentTy'
    'peID",false,["integer"]],["typeID",true,["intege'
    'r"]]],"TranslationLanguagesRecord":[["language",'
    'true,["string"]],["name",true,["string"]]],"Type'
    'BonusRecord":[["iconID",false,["integer"]],["mis'
    'cBonuses",false,["array",["model","typeBonus_Typ'
    'eBonusMiscBonuses"]]],["roleBonuses",false,["arr'
    'ay",["model","typeBonus_Bonus"]]],["typeID",true'
    ',["integer"]],["types",false,["array",["model","'
    'typeBonus_TypeBonusTypes"]]]],"TypeDogmaRecord":'
    '[["dogmaAttributes",true,["array",["model","type'
    'Dogma_TypeDogmaDogmaAttributes"]]],["dogmaEffect'
    's",true,["array",["model","typeDogma_TypeDogmaDo'
    'gmaEffects"]]],["typeID",true,["integer"]]],"Typ'
    'eElementsRecord":[["elements",true,["array",["mo'
    'del","typeElements_TypeElementsElements"]]],["ty'
    'peID",true,["integer"]]],"TypeListsRecord":[["di'
    'splayDescription",false,["model","Localized"]],['
    '"displayName",false,["model","Localized"]],["exc'
    'ludedCategoryIDs",true,["array",["integer"]]],["'
    'excludedGroupIDs",true,["array",["integer"]]],["'
    'excludedTypeIDs",true,["array",["integer"]]],["i'
    'ncludedCategoryIDs",true,["array",["integer"]]],'
    '["includedGroupIDs",true,["array",["integer"]]],'
    '["includedTypeIDs",true,["array",["integer"]]],['
    '"name",true,["string"]],["typeListID",true,["int'
    'eger"]]],"TypeMaterialsRecord":[["materials",tru'
    'e,["array",["model","typeMaterials_TypeMaterials'
    'Materials"]]],["randomizedMaterials",false,["arr'
    'ay",["model","typeMaterials_TypeMaterialsRandomi'
    'zedMaterials"]]],["typeID",true,["integer"]]],"T'
    'ypesRecord":[["basePrice",false,["number"]],["ca'
    'pacity",false,["number"]],["description",false,['
    '"model","Localized"]],["factionID",false,["integ'
    'er"]],["graphicID",false,["integer"]],["groupID"'
    ',true,["integer"]],["iconID",false,["integer"]],'
    '["isDynamicType",false,["boolean"]],["isRepackab'
    'le",false,["boolean"]],["marketGroupID",false,["'
    'integer"]],["mass",false,["number"]],["metaGroup'
    'ID",false,["integer"]],["metaLevel",false,["inte'
    'ger"]],["name",true,["model","Localized"]],["pac'
    'kagedVolume",false,["number"]],["portionSize",fa'
    'lse,["integer"]],["published",false,["boolean"]]'
    ',["raceID",false,["integer"]],["radius",false,["'
    'number"]],["shipTreeGroupID",false,["integer"]],'
    '["soundID",false,["integer"]],["techLevel",false'
    ',["integer"]],["typeID",true,["integer"]],["vari'
    'ationParentTypeID",false,["integer"]],["volume",'
    'false,["number"]]],"_changes_Keys":[["ints",true'
    ',["array",["integer"]]],["strings",true,["array"'
    ',["string"]]]],"_changes_Table":[["added",false,'
    '["model","_changes_Keys"]],["changed",false,["mo'
    'del","_changes_Keys"]],["changedLocalization",fa'
    'lse,["model","_changes_Keys"]],["fileAdded",fals'
    'e,["boolean"]],["fileRemoved",false,["boolean"]]'
    ',["fileRenamed",false,["boolean"]],["removed",fa'
    'lse,["model","_changes_Keys"]],["schemaChanged",'
    'false,["boolean"]],["table",true,["string"]]],"_'
    'schemaChangelog_ChangedField":[["change",false,['
    '"string"]],["field",true,["string"]],["renamedFr'
    'om",false,["string"]]],"_schemaChangelog_Changed'
    'Table":[["change",false,["string"]],["fields",tr'
    'ue,["array",["model","_schemaChangelog_ChangedFi'
    'eld"]]],["renamedFrom",false,["string"]],["table'
    '",true,["string"]]],"appliedProximityEffects_App'
    'liedProximityEffectsDbuffs":[["dbuffID",true,["i'
    'nteger"]],["value",true,["number"]]],"blueprints'
    '_Activity":[["materials",false,["array",["model"'
    ',"blueprints_Material"]]],["skills",false,["arra'
    'y",["model","blueprints_Skill"]]],["time",true,['
    '"integer"]]],"blueprints_BlueprintsActivities":['
    '["copying",false,["model","blueprints_Activity"]'
    '],["invention",false,["model","blueprints_Invent'
    'ionActivity"]],["manufacturing",false,["model","'
    'blueprints_ProductionActivity"]],["reaction",fal'
    'se,["model","blueprints_ProductionActivity"]],["'
    'research_material",false,["model","blueprints_Ac'
    'tivity"]],["research_time",false,["model","bluep'
    'rints_Activity"]]],"blueprints_InventionActivity'
    '":[["materials",false,["array",["model","bluepri'
    'nts_Material"]]],["products",false,["array",["mo'
    'del","blueprints_InventionProduct"]]],["skills",'
    'false,["array",["model","blueprints_Skill"]]],["'
    'time",true,["integer"]]],"blueprints_InventionPr'
    'oduct":[["probability",false,["number"]],["quant'
    'ity",true,["integer"]],["typeID",true,["integer"'
    ']]],"blueprints_Material":[["quantity",true,["in'
    'teger"]],["typeID",true,["integer"]]],"blueprint'
    's_Product":[["quantity",true,["integer"]],["type'
    'ID",true,["integer"]]],"blueprints_ProductionAct'
    'ivity":[["materials",false,["array",["model","bl'
    'ueprints_Material"]]],["products",false,["array"'
    ',["model","blueprints_Product"]]],["skills",fals'
    'e,["array",["model","blueprints_Skill"]]],["time'
    '",true,["integer"]]],"blueprints_Skill":[["level'
    '",true,["integer"]],["typeID",true,["integer"]]]'
    ',"certificates_CertificatesSkillTypes":[["advanc'
    'ed",true,["integer"]],["basic",true,["integer"]]'
    ',["elite",true,["integer"]],["improved",true,["i'
    'nteger"]],["standard",true,["integer"]],["typeID'
    '",true,["integer"]]],"cloneGrades_CloneGradesSki'
    'lls":[["level",true,["integer"]],["typeID",true,'
    '["integer"]]],"contrabandTypes_ContrabandTypesFa'
    'ctions":[["attackMinSec",true,["number"]],["conf'
    'iscateMinSec",true,["number"]],["factionID",true'
    ',["integer"]],["fineByValue",true,["number"]],["'
    'standingLoss",true,["number"]]],"controlTowerRes'
    'ources_ControlTowerResourcesResources":[["factio'
    'nID",false,["integer"]],["minSecurityLevel",fals'
    'e,["number"]],["purpose",true,["integer"]],["qua'
    'ntity",true,["integer"]],["resourceTypeID",true,'
    '["integer"]]],"dbuffCollections_DbuffCollections'
    'ItemModifiers":[["dogmaAttributeID",true,["integ'
    'er"]]],"dbuffCollections_DbuffCollectionsLocatio'
    'nGroupModifiers":[["dogmaAttributeID",true,["int'
    'eger"]],["groupID",true,["integer"]]],"dbuffColl'
    'ections_DbuffCollectionsLocationModifiers":[["do'
    'gmaAttributeID",true,["integer"]]],"dbuffCollect'
    "ions_DbuffCollectionsLocationRequiredSkillModifi"
    'ers":[["dogmaAttributeID",true,["integer"]],["sk'
    'illID",true,["integer"]]],"dogmaEffects_DogmaEff'
    'ectsModifierInfo":[["domain",true,["literal"]],['
    '"effectID",false,["integer"]],["func",true,["lit'
    'eral"]],["groupID",false,["integer"]],["modified'
    'AttributeID",false,["integer"]],["modifyingAttri'
    'buteID",false,["integer"]],["operation",false,["'
    'enum","dogmaEffects_DogmaEffectsModifierInfo_Ope'
    'ration"]],["skillTypeID",false,["integer"]]],"dy'
    "namicItemAttributes_DynamicItemAttributesAttribu"
    'teIDs":[["attributeID",true,["integer"]],["highI'
    'sGood",false,["boolean"]],["max",true,["number"]'
    '],["min",true,["number"]]],"dynamicItemAttribute'
    's_DynamicItemAttributesInputOutputMapping":[["ap'
    'plicableTypes",true,["array",["integer"]]],["res'
    'ultingType",true,["integer"]]],"epicArcs_EpicArc'
    'sMissions":[["agentID",true,["integer"]],["failM'
    'issionID",false,["integer"]],["missionID",true,['
    '"integer"]],["nextMissions",false,["array",["int'
    'eger"]]]],"expertSystems_ExpertSystemsSkillsGran'
    'ted":[["level",true,["integer"]],["typeID",true,'
    '["integer"]]],"fighterAbilitiesByType_FighterAbi'
    'litiesByTypeAbilitySlot0":[["abilityID",true,["i'
    'nteger"]]],"fighterAbilitiesByType_FighterAbilit'
    'iesByTypeAbilitySlot1":[["abilityID",true,["inte'
    'ger"]],["cooldownSeconds",true,["integer"]]],"fi'
    "ghterAbilitiesByType_FighterAbilitiesByTypeAbili"
    'tySlot2":[["abilityID",true,["integer"]],["charg'
    'es",false,["model","fighterAbilitiesByType_Fight'
    'erAbilitiesByTypeAbilitySlot2Charges"]]],"fighte'
    "rAbilitiesByType_FighterAbilitiesByTypeAbilitySl"
    'ot2Charges":[["chargeCount",true,["integer"]],["'
    'rearmTimeSeconds",true,["integer"]]],"freelanceJ'
    'obSchemas_Boolean":[["choiceLabel",true,["model"'
    ',"Localized"]],["default",true,["boolean"]],["de'
    'scription",true,["model","Localized"]],["iconID"'
    ',true,["string"]],["optionFalse",true,["model","'
    'freelanceJobSchemas_Option"]],["optionTrue",true'
    ',["model","freelanceJobSchemas_Option"]],["title'
    '",true,["model","Localized"]]],"freelanceJobSche'
    'mas_DeliveryLocation":[["acceptedValueTypes",tru'
    'e,["array",["string"]]],["description",true,["mo'
    'del","Localized"]],["iconID",true,["string"]],["'
    'maxEntries",true,["integer"]],["title",true,["mo'
    'del","Localized"]],["unsetDescription",false,["m'
    'odel","Localized"]]],"freelanceJobSchemas_Invent'
    'oryType":[["acceptedValueTypes",true,["array",["'
    'string"]]],["description",true,["model","Localiz'
    'ed"]],["iconID",true,["string"]],["title",true,['
    '"model","Localized"]],["unsetDescription",false,'
    '["model","Localized"]]],"freelanceJobSchemas_Ite'
    'mDelivery":[["deliveryLocation",true,["model","f'
    'reelanceJobSchemas_DeliveryLocation"]],["descrip'
    'tion",true,["model","Localized"]],["iconID",true'
    ',["string"]],["inventoryType",true,["model","fre'
    'elanceJobSchemas_InventoryType"]],["title",true,'
    '["model","Localized"]]],"freelanceJobSchemas_Lim'
    'it":[["description",true,["model","Localized"]],'
    '["iconID",true,["string"]],["title",true,["model'
    '","Localized"]],["unsetDescription",true,["model'
    '","Localized"]]],"freelanceJobSchemas_Matcher":['
    '["acceptedValueTypes",true,["array",["string"]]]'
    ',["description",true,["model","Localized"]],["ic'
    'onID",true,["string"]],["maxEntries",true,["inte'
    'ger"]],["optional",true,["boolean"]],["title",tr'
    'ue,["model","Localized"]],["type",true,["string"'
    ']],["unsetDescription",false,["model","Localized'
    '"]]],"freelanceJobSchemas_Multiplier":[["default'
    'Value",false,["number"]],["description",true,["m'
    'odel","Localized"]],["iconID",true,["string"]],['
    '"maxValue",true,["number"]],["minValue",true,["n'
    'umber"]],["title",true,["model","Localized"]],["'
    'unsetDescription",true,["model","Localized"]]],"'
    'freelanceJobSchemas_Option":[["description",true'
    ',["model","Localized"]],["title",true,["model","'
    'Localized"]]],"freelanceJobSchemas_Parameter":[['
    '"boolean",false,["model","freelanceJobSchemas_Bo'
    'olean"]],["itemDelivery",false,["model","freelan'
    'ceJobSchemas_ItemDelivery"]],["key",true,["strin'
    'g"]],["matcher",false,["model","freelanceJobSche'
    'mas_Matcher"]]],"freelanceJobSchemas_Schema":[["'
    'contentTags",true,["array",["string"]]],["contri'
    'butionMultiplier",false,["model","freelanceJobSc'
    'hemas_Multiplier"]],["description",true,["model"'
    ',"Localized"]],["iconID",true,["string"]],["maxC'
    'ontributionsPerParticipant",false,["model","free'
    'lanceJobSchemas_Limit"]],["maxProgressPerContrib'
    'ution",false,["model","freelanceJobSchemas_Limit'
    '"]],["name",true,["string"]],["parameters",true,'
    '["array",["model","freelanceJobSchemas_Parameter'
    '"]]],["progressDescription",true,["model","Local'
    'ized"]],["rewardDescription",true,["model","Loca'
    'lized"]],["targetDescription",true,["model","Loc'
    'alized"]],["title",true,["model","Localized"]]],'
    '"graphicMaterialSets_Color":[["a",true,["number"'
    ']],["b",true,["number"]],["g",true,["number"]],['
    '"r",true,["number"]]],"industryAssemblyLines_Ind'
    'ustryAssemblyLinesDetailsPerCategory":[["categor'
    'yID",true,["integer"]],["costMultiplier",false,['
    '"number"]],["materialMultiplier",true,["number"]'
    '],["timeMultiplier",true,["number"]]],"industryA'
    "ssemblyLines_IndustryAssemblyLinesDetailsPerGrou"
    'p":[["costMultiplier",false,["number"]],["groupI'
    'D",true,["integer"]],["materialMultiplier",true,'
    '["number"]],["timeMultiplier",true,["number"]]],'
    '"industryAssemblyLines_IndustryAssemblyLinesDeta'
    'ilsPerTypeList":[["materialMultiplier",true,["nu'
    'mber"]],["timeMultiplier",true,["number"]],["typ'
    'eListID",true,["integer"]]],"industryInstallatio'
    'nTypes_IndustryInstallationTypesAssemblyLines":['
    '["assemblyLineID",true,["integer"]]],"industryMo'
    'difierSources_Activity":[["cost",false,["array",'
    '["model","industryModifierSources_Modifier"]]],['
    '"time",false,["array",["model","industryModifier'
    'Sources_Modifier"]]]],"industryModifierSources_F'
    'ilteredModifier":[["dogmaAttributeID",true,["int'
    'eger"]],["filterID",false,["integer"]]],"industr'
    'yModifierSources_ManufacturingActivity":[["cost"'
    ',false,["array",["model","industryModifierSource'
    's_Modifier"]]],["material",false,["array",["mode'
    'l","industryModifierSources_FilteredModifier"]]]'
    ',["time",false,["array",["model","industryModifi'
    'erSources_FilteredModifier"]]]],"industryModifie'
    'rSources_Modifier":[["dogmaAttributeID",true,["i'
    'nteger"]]],"industryModifierSources_ReactionActi'
    'vity":[["material",true,["array",["model","indus'
    'tryModifierSources_FilteredModifier"]]],["time",'
    'true,["array",["model","industryModifierSources_'
    'FilteredModifier"]]]],"landmarks_LandmarksPositi'
    'on":[["x",true,["number"]],["y",true,["number"]]'
    ',["z",true,["number"]]],"linkWithShip_LinkWithSh'
    'ipDbuffs":[["dbuffID",true,["integer"]],["value"'
    ',true,["number"]]],"mapAsteroidBelts_MapAsteroid'
    'BeltsPosition":[["x",true,["number"]],["y",true,'
    '["number"]],["z",true,["number"]]],"mapAsteroidB'
    'elts_MapAsteroidBeltsStatistics":[["density",tru'
    'e,["number"]],["eccentricity",true,["number"]],['
    '"escapeVelocity",true,["number"]],["locked",true'
    ',["boolean"]],["massDust",true,["number"]],["mas'
    'sGas",false,["number"]],["orbitPeriod",true,["nu'
    'mber"]],["orbitRadius",true,["number"]],["rotati'
    'onRate",true,["number"]],["spectralClass",true,['
    '"string"]],["surfaceGravity",true,["number"]],["'
    'temperature",true,["number"]]],"mapConstellation'
    's_MapConstellationsPosition":[["x",true,["number'
    '"]],["y",true,["number"]],["z",true,["number"]]]'
    ',"mapMoons_MapMoonsAttributes":[["heightMap1",tr'
    'ue,["integer"]],["heightMap2",true,["integer"]],'
    '["shaderPreset",true,["integer"]]],"mapMoons_Map'
    'MoonsPosition":[["x",true,["number"]],["y",true,'
    '["number"]],["z",true,["number"]]],"mapMoons_Map'
    'MoonsStatistics":[["density",true,["number"]],["'
    'eccentricity",true,["number"]],["escapeVelocity"'
    ',true,["number"]],["locked",true,["boolean"]],["'
    'massDust",true,["number"]],["massGas",false,["nu'
    'mber"]],["orbitPeriod",true,["number"]],["orbitR'
    'adius",true,["number"]],["pressure",true,["numbe'
    'r"]],["rotationRate",true,["number"]],["spectral'
    'Class",true,["string"]],["surfaceGravity",true,['
    '"number"]],["temperature",true,["number"]]],"map'
    'Planets_MapPlanetsAttributes":[["heightMap1",tru'
    'e,["integer"]],["heightMap2",true,["integer"]],['
    '"population",true,["boolean"]],["shaderPreset",t'
    'rue,["integer"]]],"mapPlanets_MapPlanetsPosition'
    '":[["x",true,["number"]],["y",true,["number"]],['
    '"z",true,["number"]]],"mapPlanets_MapPlanetsStat'
    'istics":[["density",true,["number"]],["eccentric'
    'ity",true,["number"]],["escapeVelocity",true,["n'
    'umber"]],["locked",true,["boolean"]],["massDust"'
    ',true,["number"]],["massGas",false,["number"]],['
    '"orbitPeriod",false,["number"]],["orbitRadius",f'
    'alse,["number"]],["pressure",true,["number"]],["'
    'rotationRate",true,["number"]],["spectralClass",'
    'true,["string"]],["surfaceGravity",false,["numbe'
    'r"]],["temperature",true,["number"]]],"mapRegion'
    's_MapRegionsPosition":[["x",true,["number"]],["y'
    '",true,["number"]],["z",true,["number"]]],"mapSe'
    'condarySuns_MapSecondarySunsPosition":[["x",true'
    ',["number"]],["y",true,["number"]],["z",true,["n'
    'umber"]]],"mapSolarSystems_MapSolarSystemsPositi'
    'on":[["x",true,["number"]],["y",true,["number"]]'
    ',["z",true,["number"]]],"mapSolarSystems_MapSola'
    'rSystemsPosition2D":[["x",true,["number"]],["y",'
    'true,["number"]]],"mapStargates_MapStargatesDest'
    'ination":[["solarSystemID",true,["integer"]],["s'
    'targateID",true,["integer"]]],"mapStargates_MapS'
    'targatesPosition":[["x",true,["number"]],["y",tr'
    'ue,["number"]],["z",true,["number"]]],"mapStars_'
    'MapStarsStatistics":[["age",true,["number"]],["l'
    'ife",true,["number"]],["luminosity",true,["numbe'
    'r"]],["spectralClass",true,["string"]],["tempera'
    'ture",true,["number"]]],"masteries_MasteriesLeve'
    'ls":[["certificateIDs",true,["array",["integer"]'
    ']],["level",true,["integer"]]],"metaGroups_MetaG'
    'roupsColor":[["b",true,["number"]],["g",true,["n'
    'umber"]],["r",true,["number"]]],"militaryCampaig'
    'nObjectives_Annotations":[["requiredEnlistmentWi'
    'thFactionID",false,["integer"]],["restrictionToo'
    'ltip",false,["model","Localized"]],["warning1",f'
    'alse,["model","Localized"]],["warning2",false,["'
    'model","Localized"]],["warning3",false,["model",'
    '"Localized"]],["warning4",false,["model","Locali'
    'zed"]],["warning5",false,["model","Localized"]],'
    '["warning6",false,["model","Localized"]]],"milit'
    'aryCampaignObjectives_Configuration":[["name",tr'
    'ue,["string"]],["parameters",true,["array",["mod'
    'el","militaryCampaignObjectives_Parameter"]]]],"'
    'militaryCampaignObjectives_Matcher":[["values",t'
    'rue,["array",["model","militaryCampaignObjective'
    's_MatcherValues"]]]],"militaryCampaignObjectives'
    '_MatcherValues":[["valueType",true,["string"]],['
    '"values",false,["array",["string"]]]],"militaryC'
    'ampaignObjectives_Parameter":[["key",true,["stri'
    'ng"]],["matcher",false,["model","militaryCampaig'
    'nObjectives_Matcher"]]],"militaryCampaignObjecti'
    'ves_Reward":[["amountPerInterval",true,["integer'
    '"]],["issuer",true,["model","Issuer"]],["progres'
    'sInterval",true,["integer"]]],"militaryCampaignO'
    'bjectives_Rewards":[["isk",false,["model","milit'
    'aryCampaignObjectives_Reward"]],["lp",false,["mo'
    'del","militaryCampaignObjectives_Reward"]],["sta'
    'nding",false,["model","militaryCampaignObjective'
    's_Standing"]]],"militaryCampaignObjectives_Stand'
    'ing":[["gainPercentPerInterval",true,["number"]]'
    ',["issuer",true,["model","Issuer"]],["progressIn'
    'terval",true,["integer"]]],"militaryCampaigns_An'
    'notations":[["achievementUUID",false,["string"]]'
    ',["aoCampaignCardButtonImage",false,["string"]],'
    '["backgroundVideoLoop",false,["string"]],["brief'
    'ingBackground",false,["string"]],["briefingFailu'
    'reDescription",false,["model","Localized"]],["br'
    'iefingFailureHeader",false,["model","Localized"]'
    '],["briefingFinalWords",false,["model","Localize'
    'd"]],["briefingForeground",false,["string"]],["b'
    'riefingGoalDescription",false,["model","Localize'
    'd"]],["briefingHeader",false,["model","Localized'
    '"]],["briefingMiddleground",false,["string"]],["'
    'briefingSuccessDescription",false,["model","Loca'
    'lized"]],["briefingSuccessHeader",false,["model"'
    ',"Localized"]],["campaignSet",false,["string"]],'
    '["dashboardAmbientBackground",false,["string"]],'
    '["dashboardBackground",false,["string"]],["dashb'
    'oardForeground",false,["string"]],["dashboardMid'
    'dleground",false,["string"]],["finishedCampaignE'
    'nded",false,["model","Localized"]],["finishedFai'
    'lureDescription",false,["model","Localized"]],["'
    'finishedResolutionStateFailure",false,["model","'
    'Localized"]],["finishedResolutionStateSuccess",f'
    'alse,["model","Localized"]],["finishedSuccessDes'
    'cription",false,["model","Localized"]],["foregro'
    'undVideoIntro",false,["string"]],["foregroundVid'
    'eoLoop",false,["string"]],["foregroundVideoOutro'
    '",false,["string"]],["infoLabel",false,["model",'
    '"Localized"]],["infoLabelHint",false,["model","L'
    'ocalized"]],["mapFocusEntityID",false,["integer"'
    ']],["mapHeader",false,["model","Localized"]],["m'
    'apSection1Paragraph",false,["model","Localized"]'
    '],["mapSection1Title",false,["model","Localized"'
    ']],["mapSection2Paragraph",false,["model","Local'
    'ized"]],["mapSection2Title",false,["model","Loca'
    'lized"]],["mapSection3Paragraph",false,["model",'
    '"Localized"]],["mapSection3Title",false,["model"'
    ',"Localized"]],["mapSubheader",false,["model","L'
    'ocalized"]],["mapTitle",false,["model","Localize'
    'd"]],["middlegroundVideoIntro",false,["string"]]'
    ',["middlegroundVideoLoop",false,["string"]],["mi'
    'ddlegroundVideoOutro",false,["string"]],["presen'
    'tingCharacterName",false,["model","Localized"]],'
    '["presentingCharacterSubtitle",false,["model","L'
    'ocalized"]],["presentingCharacterTexturePath",fa'
    'lse,["string"]],["race",false,["string"]],["them'
    'ePack",false,["string"]],["towCampaignCardButton'
    'Image",false,["string"]],["uiIndex",false,["inte'
    'ger"]]],"missions_MissionsCourierMission":[["obj'
    'ectiveQuantity",false,["integer"]],["objectiveSi'
    'ngleton",false,["boolean"]],["objectiveTypeID",t'
    'rue,["integer"]]],"missions_MissionsExtraStandin'
    'gs":[["factionID",true,["integer"]],["standing",'
    'true,["number"]]],"missions_MissionsKillMission"'
    ':[["dropItemInMissionContainer",false,["integer"'
    ']],["dungeonID",false,["integer"]],["objectiveQu'
    'antity",false,["integer"]],["objectiveTypeID",fa'
    'lse,["integer"]]],"missions_MissionsMessages":[['
    '"kind",true,["literal"]],["text",true,["model","'
    'Localized"]]],"missions_MissionsMissionRewards":'
    '[["bonusReward",false,["model","missions_Mission'
    'sMissionRewardsBonusReward"]],["bonusTimeInterva'
    'l",false,["integer"]],["reward",false,["model","'
    'missions_MissionsMissionRewardsReward"]]],"missi'
    'ons_MissionsMissionRewardsBonusReward":[["reward'
    'Quantity",false,["integer"]],["rewardTypeID",fal'
    'se,["integer"]]],"missions_MissionsMissionReward'
    'sReward":[["rewardQuantity",false,["integer"]],['
    '"rewardTypeID",false,["integer"]]],"npcCharacter'
    's_NpcCharactersAgent":[["agentTypeID",true,["int'
    'eger"]],["divisionID",true,["integer"]],["isLoca'
    'tor",true,["boolean"]],["level",true,["integer"]'
    ']],"npcCharacters_NpcCharactersSkills":[["typeID'
    '",true,["integer"]]],"npcCorporations_NpcCorpora'
    'tionsCorporationTrades":[["typeID",true,["intege'
    'r"]],["value",true,["number"]]],"npcCorporations'
    '_NpcCorporationsDivisions":[["divisionID",true,['
    '"integer"]],["divisionNumber",true,["integer"]],'
    '["leaderID",true,["integer"]],["size",false,["in'
    'teger"]]],"npcCorporations_NpcCorporationsExchan'
    'geRates":[["corporationID",true,["integer"]],["r'
    'ate",true,["number"]]],"npcCorporations_NpcCorpo'
    'rationsInvestors":[["corporationID",true,["integ'
    'er"]],["shares",true,["integer"]]],"npcStations_'
    'Position":[["x",true,["number"]],["y",true,["num'
    'ber"]],["z",true,["number"]]],"planetResources_R'
    'eagent":[["amount_per_cycle",true,["integer"]],['
    '"cycle_period",true,["integer"]],["secured_capac'
    'ity",true,["integer"]],["type_id",true,["integer'
    '"]],["unsecured_capacity",true,["integer"]]],"pl'
    'anetSchematics_PlanetSchematicsTypes":[["isInput'
    '",true,["boolean"]],["quantity",true,["integer"]'
    '],["typeID",true,["integer"]]],"proximityTrap_Pr'
    'oximityTrapDbuffs":[["dbuffID",true,["integer"]]'
    ',["value",true,["number"]]],"races_RacesSkills":'
    '[["level",true,["integer"]],["typeID",true,["int'
    'eger"]]],"shipTreeFactions_ShipTreeFactionsEleme'
    'nts":[["elementID",true,["integer"]],["position"'
    ',true,["integer"]]],"shipTreeGroups_ShipTreeGrou'
    'psElements":[["elementID",true,["integer"]],["po'
    'sition",true,["integer"]]],"shipTreeGroups_ShipT'
    'reeGroupsPreReqSkills":[["factionID",true,["inte'
    'ger"]],["skills",true,["array",["model","shipTre'
    'eGroups_ShipTreeGroupsPreReqSkillsSkills"]]]],"s'
    'hipTreeGroups_ShipTreeGroupsPreReqSkillsSkills":'
    '[["display",true,["boolean"]],["level",true,["in'
    'teger"]],["skillTypeID",true,["integer"]]],"skil'
    'lPlans_SkillPlansMilestones":[["level",false,["i'
    'nteger"]],["typeID",true,["integer"]]],"skillPla'
    'ns_SkillPlansSkillRequirements":[["level",true,['
    '"integer"]],["typeID",true,["integer"]]],"skinrC'
    "omponentPointValues_SkinrComponentPointValuesRar"
    'ities":[["points",true,["integer"]],["rarityID",'
    'true,["integer"]]],"skinrComponents_SkinrCompone'
    'ntsAssociatedTypeIDs":[["licenseUsesGranted",tru'
    'e,["integer"]],["typeID",true,["integer"]]],"ski'
    'nrComponents_SkinrComponentsSequenceBinder":[["c'
    'ount",true,["integer"]],["itemTypeID",true,["int'
    'eger"]]],"skinrSlotsToMaterials_SkinrSlotsToMate'
    'rialsSlots":[["materialID",true,["integer"]],["s'
    'lotID",true,["integer"]]],"skinrTierThresholds_S'
    'kinrTierThresholdsTiers":[["level",true,["intege'
    'r"]],["maxPoints",true,["integer"]]],"sovereignt'
    'yUpgrades_SovereigntyUpgradesFuel":[["hourly_upk'
    'eep",true,["integer"]],["startup_cost",true,["in'
    'teger"]],["type_id",true,["integer"]]],"stationO'
    'perations_StationOperationsStationTypes":[["race'
    'ID",true,["integer"]],["typeID",true,["integer"]'
    ']],"stationStandingsRestrictions_StationStanding'
    'sRestrictionsServices":[["serviceID",true,["inte'
    'ger"]],["standing",true,["number"]]],"systemDbuf'
    'fEmitters_SystemDbuffEmittersDbuffs":[["dbuffCol'
    'lectionID",true,["integer"]],["value",true,["num'
    'ber"]]],"systemWideEffects_SystemWideEffectsDbuf'
    'fs":[["dbuffID",true,["integer"]],["value",true,'
    '["number"]]],"typeBonus_Bonus":[["bonus",false,['
    '"number"]],["bonusText",true,["model","Localized'
    '"]],["importance",true,["integer"]],["unitID",fa'
    'lse,["integer"]]],"typeBonus_TypeBonusMiscBonuse'
    's":[["bonus",false,["number"]],["bonusText",true'
    ',["model","Localized"]],["importance",true,["int'
    'eger"]],["isPositive",false,["boolean"]],["unitI'
    'D",false,["integer"]]],"typeBonus_TypeBonusTypes'
    '":[["bonuses",true,["array",["model","typeBonus_'
    'Bonus"]]],["typeID",true,["integer"]]],"typeDogm'
    'a_TypeDogmaDogmaAttributes":[["attributeID",true'
    ',["integer"]],["value",true,["number"]]],"typeDo'
    'gma_TypeDogmaDogmaEffects":[["effectID",true,["i'
    'nteger"]],["isDefault",true,["boolean"]]],"typeE'
    'lements_TypeElementsElements":[["elementID",true'
    ',["integer"]],["position",true,["integer"]]],"ty'
    'peMaterials_TypeMaterialsMaterials":[["materialT'
    'ypeID",true,["integer"]],["quantity",true,["inte'
    'ger"]]],"typeMaterials_TypeMaterialsRandomizedMa'
    'terials":[["materialTypeID",true,["integer"]],["'
    'quantityMax",true,["integer"]],["quantityMin",tr'
    'ue,["integer"]]]}'
)


def _build(name: str, values: dict[str, object]) -> object:
    return getattr(models, name)(**values)


def _convert(value: object, spec: list[object], path: str) -> object:
    if value is None:
        return None
    kind = spec[0]
    if kind == "model":
        if not isinstance(value, dict):
            raise ValueError(f"{path}: expected an object")
        name = cast(str, spec[1])
        fields = _SPECS[name]
        allowed = {cast(str, field[0]) for field in fields}
        unknown = set(value) - allowed
        if unknown:
            raise ValueError(f"{path}: unknown fields {sorted(unknown, key=str)!r}")
        result: dict[str, object] = {}
        for entry in fields:
            field_name = cast(str, entry[0])
            if field_name not in value:
                if entry[1]:
                    raise ValueError(f"{path}: missing required field {field_name!r}")
                continue
            child = cast(list[object], entry[2])
            result[field_name] = _convert(
                value[field_name], child, f"{path}.{field_name}"
            )
        return _build(name, result)
    if kind == "enum":
        name = cast(str, spec[1])
        try:
            return getattr(models, name)(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{path}: invalid enum value {value!r}") from error
    if kind == "array":
        if not isinstance(value, list):
            raise ValueError(f"{path}: expected an array")
        child = cast(list[object], spec[1])
        return [
            _convert(item, child, f"{path}[{index}]")
            for index, item in enumerate(value)
        ]
    if kind == "mapping":
        if not isinstance(value, dict) or not all(
            isinstance(key, str) for key in value
        ):
            raise ValueError(f"{path}: expected a string-keyed object")
        child = cast(list[object], spec[1])
        return {
            key: _convert(item, child, f"{path}.{key}") for key, item in value.items()
        }
    if kind == "nullable":
        return _convert(value, cast(list[object], spec[1]), path)
    if kind in {"string", "integer", "number", "boolean", "null", "literal"}:
        return value
    raise ValueError(f"{path}: unsupported generated type {kind!r}")


def _changes(record: dict[str, object]) -> models.ChangesRecord:
    """Convert a _changes record."""
    return cast(models.ChangesRecord, _convert(record, ["model", "ChangesRecord"], "$"))


def _schemaChangelog(record: dict[str, object]) -> models.SchemaChangelogRecord:
    """Convert a _schemaChangelog record."""
    return cast(
        models.SchemaChangelogRecord,
        _convert(record, ["model", "SchemaChangelogRecord"], "$"),
    )


def _sde(record: dict[str, object]) -> models.SdeRecord:
    """Convert a _sde record."""
    return cast(models.SdeRecord, _convert(record, ["model", "SdeRecord"], "$"))


def accountingEntryTypes(
    record: dict[str, object],
) -> models.AccountingEntryTypesRecord:
    """Convert a accountingEntryTypes record."""
    return cast(
        models.AccountingEntryTypesRecord,
        _convert(record, ["model", "AccountingEntryTypesRecord"], "$"),
    )


def agentTypes(record: dict[str, object]) -> models.AgentTypesRecord:
    """Convert a agentTypes record."""
    return cast(
        models.AgentTypesRecord, _convert(record, ["model", "AgentTypesRecord"], "$")
    )


def agentsInSpace(record: dict[str, object]) -> models.AgentsInSpaceRecord:
    """Convert a agentsInSpace record."""
    return cast(
        models.AgentsInSpaceRecord,
        _convert(record, ["model", "AgentsInSpaceRecord"], "$"),
    )


def ancestries(record: dict[str, object]) -> models.AncestriesRecord:
    """Convert a ancestries record."""
    return cast(
        models.AncestriesRecord, _convert(record, ["model", "AncestriesRecord"], "$")
    )


def appliedProximityEffects(
    record: dict[str, object],
) -> models.AppliedProximityEffectsRecord:
    """Convert a appliedProximityEffects record."""
    return cast(
        models.AppliedProximityEffectsRecord,
        _convert(record, ["model", "AppliedProximityEffectsRecord"], "$"),
    )


def archetypes(record: dict[str, object]) -> models.ArchetypesRecord:
    """Convert a archetypes record."""
    return cast(
        models.ArchetypesRecord, _convert(record, ["model", "ArchetypesRecord"], "$")
    )


def bloodlines(record: dict[str, object]) -> models.BloodlinesRecord:
    """Convert a bloodlines record."""
    return cast(
        models.BloodlinesRecord, _convert(record, ["model", "BloodlinesRecord"], "$")
    )


def blueprints(record: dict[str, object]) -> models.BlueprintsRecord:
    """Convert a blueprints record."""
    return cast(
        models.BlueprintsRecord, _convert(record, ["model", "BlueprintsRecord"], "$")
    )


def categories(record: dict[str, object]) -> models.CategoriesRecord:
    """Convert a categories record."""
    return cast(
        models.CategoriesRecord, _convert(record, ["model", "CategoriesRecord"], "$")
    )


def certificates(record: dict[str, object]) -> models.CertificatesRecord:
    """Convert a certificates record."""
    return cast(
        models.CertificatesRecord,
        _convert(record, ["model", "CertificatesRecord"], "$"),
    )


def characterAttributes(record: dict[str, object]) -> models.CharacterAttributesRecord:
    """Convert a characterAttributes record."""
    return cast(
        models.CharacterAttributesRecord,
        _convert(record, ["model", "CharacterAttributesRecord"], "$"),
    )


def characterTitles(record: dict[str, object]) -> models.CharacterTitlesRecord:
    """Convert a characterTitles record."""
    return cast(
        models.CharacterTitlesRecord,
        _convert(record, ["model", "CharacterTitlesRecord"], "$"),
    )


def cloneGrades(record: dict[str, object]) -> models.CloneGradesRecord:
    """Convert a cloneGrades record."""
    return cast(
        models.CloneGradesRecord, _convert(record, ["model", "CloneGradesRecord"], "$")
    )


def compressibleTypes(record: dict[str, object]) -> models.CompressibleTypesRecord:
    """Convert a compressibleTypes record."""
    return cast(
        models.CompressibleTypesRecord,
        _convert(record, ["model", "CompressibleTypesRecord"], "$"),
    )


def contrabandTypes(record: dict[str, object]) -> models.ContrabandTypesRecord:
    """Convert a contrabandTypes record."""
    return cast(
        models.ContrabandTypesRecord,
        _convert(record, ["model", "ContrabandTypesRecord"], "$"),
    )


def controlTowerResources(
    record: dict[str, object],
) -> models.ControlTowerResourcesRecord:
    """Convert a controlTowerResources record."""
    return cast(
        models.ControlTowerResourcesRecord,
        _convert(record, ["model", "ControlTowerResourcesRecord"], "$"),
    )


def corporationActivities(
    record: dict[str, object],
) -> models.CorporationActivitiesRecord:
    """Convert a corporationActivities record."""
    return cast(
        models.CorporationActivitiesRecord,
        _convert(record, ["model", "CorporationActivitiesRecord"], "$"),
    )


def corporationRoleGroups(
    record: dict[str, object],
) -> models.CorporationRoleGroupsRecord:
    """Convert a corporationRoleGroups record."""
    return cast(
        models.CorporationRoleGroupsRecord,
        _convert(record, ["model", "CorporationRoleGroupsRecord"], "$"),
    )


def corporationRoles(record: dict[str, object]) -> models.CorporationRolesRecord:
    """Convert a corporationRoles record."""
    return cast(
        models.CorporationRolesRecord,
        _convert(record, ["model", "CorporationRolesRecord"], "$"),
    )


def dbuffCollections(record: dict[str, object]) -> models.DbuffCollectionsRecord:
    """Convert a dbuffCollections record."""
    return cast(
        models.DbuffCollectionsRecord,
        _convert(record, ["model", "DbuffCollectionsRecord"], "$"),
    )


def dogmaAttributeCategories(
    record: dict[str, object],
) -> models.DogmaAttributeCategoriesRecord:
    """Convert a dogmaAttributeCategories record."""
    return cast(
        models.DogmaAttributeCategoriesRecord,
        _convert(record, ["model", "DogmaAttributeCategoriesRecord"], "$"),
    )


def dogmaAttributes(record: dict[str, object]) -> models.DogmaAttributesRecord:
    """Convert a dogmaAttributes record."""
    return cast(
        models.DogmaAttributesRecord,
        _convert(record, ["model", "DogmaAttributesRecord"], "$"),
    )


def dogmaEffects(record: dict[str, object]) -> models.DogmaEffectsRecord:
    """Convert a dogmaEffects record."""
    return cast(
        models.DogmaEffectsRecord,
        _convert(record, ["model", "DogmaEffectsRecord"], "$"),
    )


def dogmaUnits(record: dict[str, object]) -> models.DogmaUnitsRecord:
    """Convert a dogmaUnits record."""
    return cast(
        models.DogmaUnitsRecord, _convert(record, ["model", "DogmaUnitsRecord"], "$")
    )


def dungeons(record: dict[str, object]) -> models.DungeonsRecord:
    """Convert a dungeons record."""
    return cast(
        models.DungeonsRecord, _convert(record, ["model", "DungeonsRecord"], "$")
    )


def dynamicItemAttributes(
    record: dict[str, object],
) -> models.DynamicItemAttributesRecord:
    """Convert a dynamicItemAttributes record."""
    return cast(
        models.DynamicItemAttributesRecord,
        _convert(record, ["model", "DynamicItemAttributesRecord"], "$"),
    )


def epicArcs(record: dict[str, object]) -> models.EpicArcsRecord:
    """Convert a epicArcs record."""
    return cast(
        models.EpicArcsRecord, _convert(record, ["model", "EpicArcsRecord"], "$")
    )


def expertSystems(record: dict[str, object]) -> models.ExpertSystemsRecord:
    """Convert a expertSystems record."""
    return cast(
        models.ExpertSystemsRecord,
        _convert(record, ["model", "ExpertSystemsRecord"], "$"),
    )


def factions(record: dict[str, object]) -> models.FactionsRecord:
    """Convert a factions record."""
    return cast(
        models.FactionsRecord, _convert(record, ["model", "FactionsRecord"], "$")
    )


def fighterAbilities(record: dict[str, object]) -> models.FighterAbilitiesRecord:
    """Convert a fighterAbilities record."""
    return cast(
        models.FighterAbilitiesRecord,
        _convert(record, ["model", "FighterAbilitiesRecord"], "$"),
    )


def fighterAbilitiesByType(
    record: dict[str, object],
) -> models.FighterAbilitiesByTypeRecord:
    """Convert a fighterAbilitiesByType record."""
    return cast(
        models.FighterAbilitiesByTypeRecord,
        _convert(record, ["model", "FighterAbilitiesByTypeRecord"], "$"),
    )


def freelanceJobSchemas(record: dict[str, object]) -> models.FreelanceJobSchemasRecord:
    """Convert a freelanceJobSchemas record."""
    return cast(
        models.FreelanceJobSchemasRecord,
        _convert(record, ["model", "FreelanceJobSchemasRecord"], "$"),
    )


def graphicMaterialSets(record: dict[str, object]) -> models.GraphicMaterialSetsRecord:
    """Convert a graphicMaterialSets record."""
    return cast(
        models.GraphicMaterialSetsRecord,
        _convert(record, ["model", "GraphicMaterialSetsRecord"], "$"),
    )


def graphics(record: dict[str, object]) -> models.GraphicsRecord:
    """Convert a graphics record."""
    return cast(
        models.GraphicsRecord, _convert(record, ["model", "GraphicsRecord"], "$")
    )


def groups(record: dict[str, object]) -> models.GroupsRecord:
    """Convert a groups record."""
    return cast(models.GroupsRecord, _convert(record, ["model", "GroupsRecord"], "$"))


def icons(record: dict[str, object]) -> models.IconsRecord:
    """Convert a icons record."""
    return cast(models.IconsRecord, _convert(record, ["model", "IconsRecord"], "$"))


def industryActivities(record: dict[str, object]) -> models.IndustryActivitiesRecord:
    """Convert a industryActivities record."""
    return cast(
        models.IndustryActivitiesRecord,
        _convert(record, ["model", "IndustryActivitiesRecord"], "$"),
    )


def industryAssemblyLines(
    record: dict[str, object],
) -> models.IndustryAssemblyLinesRecord:
    """Convert a industryAssemblyLines record."""
    return cast(
        models.IndustryAssemblyLinesRecord,
        _convert(record, ["model", "IndustryAssemblyLinesRecord"], "$"),
    )


def industryInstallationTypes(
    record: dict[str, object],
) -> models.IndustryInstallationTypesRecord:
    """Convert a industryInstallationTypes record."""
    return cast(
        models.IndustryInstallationTypesRecord,
        _convert(record, ["model", "IndustryInstallationTypesRecord"], "$"),
    )


def industryModifierSources(
    record: dict[str, object],
) -> models.IndustryModifierSourcesRecord:
    """Convert a industryModifierSources record."""
    return cast(
        models.IndustryModifierSourcesRecord,
        _convert(record, ["model", "IndustryModifierSourcesRecord"], "$"),
    )


def industryTargetFilters(
    record: dict[str, object],
) -> models.IndustryTargetFiltersRecord:
    """Convert a industryTargetFilters record."""
    return cast(
        models.IndustryTargetFiltersRecord,
        _convert(record, ["model", "IndustryTargetFiltersRecord"], "$"),
    )


def landmarks(record: dict[str, object]) -> models.LandmarksRecord:
    """Convert a landmarks record."""
    return cast(
        models.LandmarksRecord, _convert(record, ["model", "LandmarksRecord"], "$")
    )


def linkWithShip(record: dict[str, object]) -> models.LinkWithShipRecord:
    """Convert a linkWithShip record."""
    return cast(
        models.LinkWithShipRecord,
        _convert(record, ["model", "LinkWithShipRecord"], "$"),
    )


def mapAsteroidBelts(record: dict[str, object]) -> models.MapAsteroidBeltsRecord:
    """Convert a mapAsteroidBelts record."""
    return cast(
        models.MapAsteroidBeltsRecord,
        _convert(record, ["model", "MapAsteroidBeltsRecord"], "$"),
    )


def mapConstellations(record: dict[str, object]) -> models.MapConstellationsRecord:
    """Convert a mapConstellations record."""
    return cast(
        models.MapConstellationsRecord,
        _convert(record, ["model", "MapConstellationsRecord"], "$"),
    )


def mapMoons(record: dict[str, object]) -> models.MapMoonsRecord:
    """Convert a mapMoons record."""
    return cast(
        models.MapMoonsRecord, _convert(record, ["model", "MapMoonsRecord"], "$")
    )


def mapPlanets(record: dict[str, object]) -> models.MapPlanetsRecord:
    """Convert a mapPlanets record."""
    return cast(
        models.MapPlanetsRecord, _convert(record, ["model", "MapPlanetsRecord"], "$")
    )


def mapRegions(record: dict[str, object]) -> models.MapRegionsRecord:
    """Convert a mapRegions record."""
    return cast(
        models.MapRegionsRecord, _convert(record, ["model", "MapRegionsRecord"], "$")
    )


def mapSecondarySuns(record: dict[str, object]) -> models.MapSecondarySunsRecord:
    """Convert a mapSecondarySuns record."""
    return cast(
        models.MapSecondarySunsRecord,
        _convert(record, ["model", "MapSecondarySunsRecord"], "$"),
    )


def mapSolarSystems(record: dict[str, object]) -> models.MapSolarSystemsRecord:
    """Convert a mapSolarSystems record."""
    return cast(
        models.MapSolarSystemsRecord,
        _convert(record, ["model", "MapSolarSystemsRecord"], "$"),
    )


def mapStargates(record: dict[str, object]) -> models.MapStargatesRecord:
    """Convert a mapStargates record."""
    return cast(
        models.MapStargatesRecord,
        _convert(record, ["model", "MapStargatesRecord"], "$"),
    )


def mapStars(record: dict[str, object]) -> models.MapStarsRecord:
    """Convert a mapStars record."""
    return cast(
        models.MapStarsRecord, _convert(record, ["model", "MapStarsRecord"], "$")
    )


def marketGroups(record: dict[str, object]) -> models.MarketGroupsRecord:
    """Convert a marketGroups record."""
    return cast(
        models.MarketGroupsRecord,
        _convert(record, ["model", "MarketGroupsRecord"], "$"),
    )


def masteries(record: dict[str, object]) -> models.MasteriesRecord:
    """Convert a masteries record."""
    return cast(
        models.MasteriesRecord, _convert(record, ["model", "MasteriesRecord"], "$")
    )


def mercenaryTacticalOperations(
    record: dict[str, object],
) -> models.MercenaryTacticalOperationsRecord:
    """Convert a mercenaryTacticalOperations record."""
    return cast(
        models.MercenaryTacticalOperationsRecord,
        _convert(record, ["model", "MercenaryTacticalOperationsRecord"], "$"),
    )


def metaGroups(record: dict[str, object]) -> models.MetaGroupsRecord:
    """Convert a metaGroups record."""
    return cast(
        models.MetaGroupsRecord, _convert(record, ["model", "MetaGroupsRecord"], "$")
    )


def metenoxMoonDrill(record: dict[str, object]) -> models.MetenoxMoonDrillRecord:
    """Convert a metenoxMoonDrill record."""
    return cast(
        models.MetenoxMoonDrillRecord,
        _convert(record, ["model", "MetenoxMoonDrillRecord"], "$"),
    )


def militaryCampaignObjectives(
    record: dict[str, object],
) -> models.MilitaryCampaignObjectivesRecord:
    """Convert a militaryCampaignObjectives record."""
    return cast(
        models.MilitaryCampaignObjectivesRecord,
        _convert(record, ["model", "MilitaryCampaignObjectivesRecord"], "$"),
    )


def militaryCampaigns(record: dict[str, object]) -> models.MilitaryCampaignsRecord:
    """Convert a militaryCampaigns record."""
    return cast(
        models.MilitaryCampaignsRecord,
        _convert(record, ["model", "MilitaryCampaignsRecord"], "$"),
    )


def missions(record: dict[str, object]) -> models.MissionsRecord:
    """Convert a missions record."""
    return cast(
        models.MissionsRecord, _convert(record, ["model", "MissionsRecord"], "$")
    )


def notificationTypes(record: dict[str, object]) -> models.NotificationTypesRecord:
    """Convert a notificationTypes record."""
    return cast(
        models.NotificationTypesRecord,
        _convert(record, ["model", "NotificationTypesRecord"], "$"),
    )


def npcCharacters(record: dict[str, object]) -> models.NpcCharactersRecord:
    """Convert a npcCharacters record."""
    return cast(
        models.NpcCharactersRecord,
        _convert(record, ["model", "NpcCharactersRecord"], "$"),
    )


def npcCorporationDivisions(
    record: dict[str, object],
) -> models.NpcCorporationDivisionsRecord:
    """Convert a npcCorporationDivisions record."""
    return cast(
        models.NpcCorporationDivisionsRecord,
        _convert(record, ["model", "NpcCorporationDivisionsRecord"], "$"),
    )


def npcCorporations(record: dict[str, object]) -> models.NpcCorporationsRecord:
    """Convert a npcCorporations record."""
    return cast(
        models.NpcCorporationsRecord,
        _convert(record, ["model", "NpcCorporationsRecord"], "$"),
    )


def npcStations(record: dict[str, object]) -> models.NpcStationsRecord:
    """Convert a npcStations record."""
    return cast(
        models.NpcStationsRecord, _convert(record, ["model", "NpcStationsRecord"], "$")
    )


def planetResources(record: dict[str, object]) -> models.PlanetResourcesRecord:
    """Convert a planetResources record."""
    return cast(
        models.PlanetResourcesRecord,
        _convert(record, ["model", "PlanetResourcesRecord"], "$"),
    )


def planetSchematics(record: dict[str, object]) -> models.PlanetSchematicsRecord:
    """Convert a planetSchematics record."""
    return cast(
        models.PlanetSchematicsRecord,
        _convert(record, ["model", "PlanetSchematicsRecord"], "$"),
    )


def proximityTrap(record: dict[str, object]) -> models.ProximityTrapRecord:
    """Convert a proximityTrap record."""
    return cast(
        models.ProximityTrapRecord,
        _convert(record, ["model", "ProximityTrapRecord"], "$"),
    )


def races(record: dict[str, object]) -> models.RacesRecord:
    """Convert a races record."""
    return cast(models.RacesRecord, _convert(record, ["model", "RacesRecord"], "$"))


def schoolMap(record: dict[str, object]) -> models.SchoolMapRecord:
    """Convert a schoolMap record."""
    return cast(
        models.SchoolMapRecord, _convert(record, ["model", "SchoolMapRecord"], "$")
    )


def schools(record: dict[str, object]) -> models.SchoolsRecord:
    """Convert a schools record."""
    return cast(models.SchoolsRecord, _convert(record, ["model", "SchoolsRecord"], "$"))


def shipTreeElements(record: dict[str, object]) -> models.ShipTreeElementsRecord:
    """Convert a shipTreeElements record."""
    return cast(
        models.ShipTreeElementsRecord,
        _convert(record, ["model", "ShipTreeElementsRecord"], "$"),
    )


def shipTreeFactions(record: dict[str, object]) -> models.ShipTreeFactionsRecord:
    """Convert a shipTreeFactions record."""
    return cast(
        models.ShipTreeFactionsRecord,
        _convert(record, ["model", "ShipTreeFactionsRecord"], "$"),
    )


def shipTreeGroups(record: dict[str, object]) -> models.ShipTreeGroupsRecord:
    """Convert a shipTreeGroups record."""
    return cast(
        models.ShipTreeGroupsRecord,
        _convert(record, ["model", "ShipTreeGroupsRecord"], "$"),
    )


def skillPlans(record: dict[str, object]) -> models.SkillPlansRecord:
    """Convert a skillPlans record."""
    return cast(
        models.SkillPlansRecord, _convert(record, ["model", "SkillPlansRecord"], "$")
    )


def skinLicenses(record: dict[str, object]) -> models.SkinLicensesRecord:
    """Convert a skinLicenses record."""
    return cast(
        models.SkinLicensesRecord,
        _convert(record, ["model", "SkinLicensesRecord"], "$"),
    )


def skinMaterials(record: dict[str, object]) -> models.SkinMaterialsRecord:
    """Convert a skinMaterials record."""
    return cast(
        models.SkinMaterialsRecord,
        _convert(record, ["model", "SkinMaterialsRecord"], "$"),
    )


def skinrComponentCategories(
    record: dict[str, object],
) -> models.SkinrComponentCategoriesRecord:
    """Convert a skinrComponentCategories record."""
    return cast(
        models.SkinrComponentCategoriesRecord,
        _convert(record, ["model", "SkinrComponentCategoriesRecord"], "$"),
    )


def skinrComponentPointValues(
    record: dict[str, object],
) -> models.SkinrComponentPointValuesRecord:
    """Convert a skinrComponentPointValues record."""
    return cast(
        models.SkinrComponentPointValuesRecord,
        _convert(record, ["model", "SkinrComponentPointValuesRecord"], "$"),
    )


def skinrComponentRarities(
    record: dict[str, object],
) -> models.SkinrComponentRaritiesRecord:
    """Convert a skinrComponentRarities record."""
    return cast(
        models.SkinrComponentRaritiesRecord,
        _convert(record, ["model", "SkinrComponentRaritiesRecord"], "$"),
    )


def skinrComponents(record: dict[str, object]) -> models.SkinrComponentsRecord:
    """Convert a skinrComponents record."""
    return cast(
        models.SkinrComponentsRecord,
        _convert(record, ["model", "SkinrComponentsRecord"], "$"),
    )


def skinrSlotCategories(record: dict[str, object]) -> models.SkinrSlotCategoriesRecord:
    """Convert a skinrSlotCategories record."""
    return cast(
        models.SkinrSlotCategoriesRecord,
        _convert(record, ["model", "SkinrSlotCategoriesRecord"], "$"),
    )


def skinrSlotConfigurations(
    record: dict[str, object],
) -> models.SkinrSlotConfigurationsRecord:
    """Convert a skinrSlotConfigurations record."""
    return cast(
        models.SkinrSlotConfigurationsRecord,
        _convert(record, ["model", "SkinrSlotConfigurationsRecord"], "$"),
    )


def skinrSlotNames(record: dict[str, object]) -> models.SkinrSlotNamesRecord:
    """Convert a skinrSlotNames record."""
    return cast(
        models.SkinrSlotNamesRecord,
        _convert(record, ["model", "SkinrSlotNamesRecord"], "$"),
    )


def skinrSlots(record: dict[str, object]) -> models.SkinrSlotsRecord:
    """Convert a skinrSlots record."""
    return cast(
        models.SkinrSlotsRecord, _convert(record, ["model", "SkinrSlotsRecord"], "$")
    )


def skinrSlotsToMaterials(
    record: dict[str, object],
) -> models.SkinrSlotsToMaterialsRecord:
    """Convert a skinrSlotsToMaterials record."""
    return cast(
        models.SkinrSlotsToMaterialsRecord,
        _convert(record, ["model", "SkinrSlotsToMaterialsRecord"], "$"),
    )


def skinrTierThresholds(record: dict[str, object]) -> models.SkinrTierThresholdsRecord:
    """Convert a skinrTierThresholds record."""
    return cast(
        models.SkinrTierThresholdsRecord,
        _convert(record, ["model", "SkinrTierThresholdsRecord"], "$"),
    )


def skins(record: dict[str, object]) -> models.SkinsRecord:
    """Convert a skins record."""
    return cast(models.SkinsRecord, _convert(record, ["model", "SkinsRecord"], "$"))


def sovereigntyUpgrades(record: dict[str, object]) -> models.SovereigntyUpgradesRecord:
    """Convert a sovereigntyUpgrades record."""
    return cast(
        models.SovereigntyUpgradesRecord,
        _convert(record, ["model", "SovereigntyUpgradesRecord"], "$"),
    )


def stationOperations(record: dict[str, object]) -> models.StationOperationsRecord:
    """Convert a stationOperations record."""
    return cast(
        models.StationOperationsRecord,
        _convert(record, ["model", "StationOperationsRecord"], "$"),
    )


def stationServices(record: dict[str, object]) -> models.StationServicesRecord:
    """Convert a stationServices record."""
    return cast(
        models.StationServicesRecord,
        _convert(record, ["model", "StationServicesRecord"], "$"),
    )


def stationStandingsRestrictions(
    record: dict[str, object],
) -> models.StationStandingsRestrictionsRecord:
    """Convert a stationStandingsRestrictions record."""
    return cast(
        models.StationStandingsRestrictionsRecord,
        _convert(record, ["model", "StationStandingsRestrictionsRecord"], "$"),
    )


def systemDbuffEmitters(record: dict[str, object]) -> models.SystemDbuffEmittersRecord:
    """Convert a systemDbuffEmitters record."""
    return cast(
        models.SystemDbuffEmittersRecord,
        _convert(record, ["model", "SystemDbuffEmittersRecord"], "$"),
    )


def systemWideEffects(record: dict[str, object]) -> models.SystemWideEffectsRecord:
    """Convert a systemWideEffects record."""
    return cast(
        models.SystemWideEffectsRecord,
        _convert(record, ["model", "SystemWideEffectsRecord"], "$"),
    )


def translationLanguages(
    record: dict[str, object],
) -> models.TranslationLanguagesRecord:
    """Convert a translationLanguages record."""
    return cast(
        models.TranslationLanguagesRecord,
        _convert(record, ["model", "TranslationLanguagesRecord"], "$"),
    )


def typeBonus(record: dict[str, object]) -> models.TypeBonusRecord:
    """Convert a typeBonus record."""
    return cast(
        models.TypeBonusRecord, _convert(record, ["model", "TypeBonusRecord"], "$")
    )


def typeDogma(record: dict[str, object]) -> models.TypeDogmaRecord:
    """Convert a typeDogma record."""
    return cast(
        models.TypeDogmaRecord, _convert(record, ["model", "TypeDogmaRecord"], "$")
    )


def typeElements(record: dict[str, object]) -> models.TypeElementsRecord:
    """Convert a typeElements record."""
    return cast(
        models.TypeElementsRecord,
        _convert(record, ["model", "TypeElementsRecord"], "$"),
    )


def typeLists(record: dict[str, object]) -> models.TypeListsRecord:
    """Convert a typeLists record."""
    return cast(
        models.TypeListsRecord, _convert(record, ["model", "TypeListsRecord"], "$")
    )


def typeMaterials(record: dict[str, object]) -> models.TypeMaterialsRecord:
    """Convert a typeMaterials record."""
    return cast(
        models.TypeMaterialsRecord,
        _convert(record, ["model", "TypeMaterialsRecord"], "$"),
    )


def types(record: dict[str, object]) -> models.TypesRecord:
    """Convert a types record."""
    return cast(models.TypesRecord, _convert(record, ["model", "TypesRecord"], "$"))
