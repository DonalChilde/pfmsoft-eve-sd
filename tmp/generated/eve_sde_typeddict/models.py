"""Generated SDE record models.

Release: 20261202T110648Z
Build: 3772124
Format: typeddict
"""

from enum import IntEnum
from typing import Literal, NotRequired, TypedDict


# Common models


class Issuer(TypedDict):
    """Generated schema object."""

    allianceID: NotRequired[int]
    characterID: NotRequired[int]
    corporationID: NotRequired[int]
    factionID: NotRequired[int]


class Localized(TypedDict):
    """Generated schema object."""

    de: NotRequired[str]
    en: str
    es: NotRequired[str]
    fr: NotRequired[str]
    ja: NotRequired[str]
    ko: NotRequired[str]
    ru: NotRequired[str]
    zh: NotRequired[str]


# Dataset models


class _changes_Keys(TypedDict):
    """Generated schema object."""

    ints: list[int]
    strings: list[str]


class _changes_Table(TypedDict):
    """Generated schema object."""

    added: NotRequired[_changes_Keys]
    changed: NotRequired[_changes_Keys]
    changedLocalization: NotRequired[_changes_Keys]
    fileAdded: NotRequired[bool]
    fileRemoved: NotRequired[bool]
    fileRenamed: NotRequired[bool]
    removed: NotRequired[_changes_Keys]
    schemaChanged: NotRequired[bool]
    table: str


class _schemaChangelog_ChangedField(TypedDict):
    """Generated schema object."""

    change: NotRequired[str]
    field: str
    renamedFrom: NotRequired[str]


class _schemaChangelog_ChangedTable(TypedDict):
    """Generated schema object."""

    change: NotRequired[str]
    fields: list[_schemaChangelog_ChangedField]
    renamedFrom: NotRequired[str]
    table: str


class AccountingEntryTypesRecord(TypedDict):
    """Generated schema object."""

    accountingEntryTypeID: int
    description: NotRequired[Localized]
    internalName: str
    journalMessage: NotRequired[Localized]
    name: Localized


class AgentsInSpaceRecord(TypedDict):
    """Generated schema object."""

    agentID: int
    dungeonID: int
    solarSystemID: int
    spawnPointID: int
    typeID: int


class AgentTypesRecord(TypedDict):
    """Generated schema object."""

    agentTypeID: int
    name: str


class AncestriesRecord(TypedDict):
    """Generated schema object."""

    ancestryID: int
    bloodlineID: int
    charisma: int
    description: NotRequired[Localized]
    iconID: NotRequired[int]
    intelligence: int
    memory: int
    name: NotRequired[Localized]
    perception: int
    shortDescription: NotRequired[str]
    willpower: int


class appliedProximityEffects_AppliedProximityEffectsDbuffs(TypedDict):
    """Generated schema object."""

    dbuffID: int
    value: int | float


class AppliedProximityEffectsRecord(TypedDict):
    """Generated schema object."""

    dbuffs: NotRequired[list[appliedProximityEffects_AppliedProximityEffectsDbuffs]]
    delaySeconds: NotRequired[int]
    radius: NotRequired[int]
    typeID: int


class ArchetypesRecord(TypedDict):
    """Generated schema object."""

    archetypeID: int
    description: NotRequired[Localized]
    title: NotRequired[Localized]


class BloodlinesRecord(TypedDict):
    """Generated schema object."""

    bloodlineID: int
    charisma: int
    corporationID: int
    description: NotRequired[Localized]
    iconID: NotRequired[int]
    intelligence: int
    memory: int
    name: Localized
    perception: int
    raceID: int
    willpower: int


class blueprints_Activity(TypedDict):
    """Generated schema object."""

    materials: NotRequired[list[blueprints_Material]]
    skills: NotRequired[list[blueprints_Skill]]
    time: int


class blueprints_BlueprintsActivities(TypedDict):
    """Generated schema object."""

    copying: NotRequired[blueprints_Activity]
    invention: NotRequired[blueprints_InventionActivity]
    manufacturing: NotRequired[blueprints_ProductionActivity]
    reaction: NotRequired[blueprints_ProductionActivity]
    research_material: NotRequired[blueprints_Activity]
    research_time: NotRequired[blueprints_Activity]


class blueprints_InventionActivity(TypedDict):
    """Generated schema object."""

    materials: NotRequired[list[blueprints_Material]]
    products: NotRequired[list[blueprints_InventionProduct]]
    skills: NotRequired[list[blueprints_Skill]]
    time: int


class blueprints_InventionProduct(TypedDict):
    """Generated schema object."""

    probability: NotRequired[int | float]
    quantity: int
    typeID: int


class blueprints_Material(TypedDict):
    """Generated schema object."""

    quantity: int
    typeID: int


class blueprints_Product(TypedDict):
    """Generated schema object."""

    quantity: int
    typeID: int


class blueprints_ProductionActivity(TypedDict):
    """Generated schema object."""

    materials: NotRequired[list[blueprints_Material]]
    products: NotRequired[list[blueprints_Product]]
    skills: NotRequired[list[blueprints_Skill]]
    time: int


class blueprints_Skill(TypedDict):
    """Generated schema object."""

    level: int
    typeID: int


class BlueprintsRecord(TypedDict):
    """Generated schema object."""

    activities: blueprints_BlueprintsActivities
    blueprintTypeID: int
    maxProductionLimit: int


class CategoriesRecord(TypedDict):
    """Generated schema object."""

    categoryID: int
    iconID: NotRequired[int]
    name: Localized
    published: bool


class certificates_CertificatesSkillTypes(TypedDict):
    """Generated schema object."""

    advanced: int
    basic: int
    elite: int
    improved: int
    standard: int
    typeID: int


class CertificatesRecord(TypedDict):
    """Generated schema object."""

    certificateID: int
    description: Localized
    groupID: int
    name: Localized
    recommendedFor: NotRequired[list[int]]
    skillTypes: list[certificates_CertificatesSkillTypes]


class ChangesRecord(TypedDict):
    """Generated schema object."""

    comparedWith: str
    tables: list[_changes_Table]


class CharacterAttributesRecord(TypedDict):
    """Generated schema object."""

    attributeID: int
    description: str
    iconID: int
    name: Localized
    notes: str
    shortDescription: str


class CharacterTitlesRecord(TypedDict):
    """Generated schema object."""

    name: Localized
    titleID: str


class cloneGrades_CloneGradesSkills(TypedDict):
    """Generated schema object."""

    level: int
    typeID: int


class CloneGradesRecord(TypedDict):
    """Generated schema object."""

    cloneGradeID: int
    name: str
    skills: list[cloneGrades_CloneGradesSkills]


class CompressibleTypesRecord(TypedDict):
    """Generated schema object."""

    compressedTypeID: int
    typeID: int


class contrabandTypes_ContrabandTypesFactions(TypedDict):
    """Generated schema object."""

    attackMinSec: int | float
    confiscateMinSec: int | float
    factionID: int
    fineByValue: int | float
    standingLoss: int | float


class ContrabandTypesRecord(TypedDict):
    """Generated schema object."""

    factions: list[contrabandTypes_ContrabandTypesFactions]
    typeID: int


class controlTowerResources_ControlTowerResourcesResources(TypedDict):
    """Generated schema object."""

    factionID: NotRequired[int]
    minSecurityLevel: NotRequired[int | float]
    purpose: int
    quantity: int
    resourceTypeID: int


class ControlTowerResourcesRecord(TypedDict):
    """Generated schema object."""

    resources: list[controlTowerResources_ControlTowerResourcesResources]
    typeID: int


class CorporationActivitiesRecord(TypedDict):
    """Generated schema object."""

    activityID: int
    name: Localized


class CorporationRoleGroupsRecord(TypedDict):
    """Generated schema object."""

    appliesTo: str
    appliesToGrantable: str
    isDivisional: bool
    isLocational: bool
    name: Localized
    roleGroupID: int


class CorporationRolesRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    name: Localized
    roleGroupIDs: list[int]
    roleID: int
    shortName: str


class dbuffCollections_DbuffCollectionsItemModifiers(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int


class dbuffCollections_DbuffCollectionsLocationGroupModifiers(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int
    groupID: int


class dbuffCollections_DbuffCollectionsLocationModifiers(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int


class dbuffCollections_DbuffCollectionsLocationRequiredSkillModifiers(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int
    skillID: int


class DbuffCollectionsRecord(TypedDict):
    """Generated schema object."""

    aggregateMode: str
    dbuffCollectionID: int
    developerDescription: str
    displayName: NotRequired[Localized]
    itemModifiers: list[dbuffCollections_DbuffCollectionsItemModifiers]
    locationGroupModifiers: list[
        dbuffCollections_DbuffCollectionsLocationGroupModifiers
    ]
    locationModifiers: list[dbuffCollections_DbuffCollectionsLocationModifiers]
    locationRequiredSkillModifiers: list[
        dbuffCollections_DbuffCollectionsLocationRequiredSkillModifiers
    ]
    operationName: str
    showOutputValueInUI: str


class DogmaAttributeCategoriesRecord(TypedDict):
    """Generated schema object."""

    categoryID: int
    description: NotRequired[str]
    name: str


class DogmaAttributesRecord(TypedDict):
    """Generated schema object."""

    attributeCategoryID: NotRequired[int]
    attributeID: int
    chargeRechargeTimeID: NotRequired[int]
    dataType: dogmaAttributes_DataType
    defaultValue: int | float
    description: NotRequired[str]
    displayName: NotRequired[Localized]
    displayWhenZero: NotRequired[bool]
    highIsGood: bool
    iconID: NotRequired[int]
    maxAttributeID: NotRequired[int]
    minAttributeID: NotRequired[int]
    name: str
    published: bool
    stackable: bool
    tooltipDescription: NotRequired[Localized]
    tooltipTitle: NotRequired[Localized]
    unitID: NotRequired[int]


class dogmaEffects_DogmaEffectsModifierInfo(TypedDict):
    """Generated schema object."""

    domain: dogmaEffects_DogmaEffectsModifierInfo_Domain
    effectID: NotRequired[int]
    func: dogmaEffects_DogmaEffectsModifierInfo_Func
    groupID: NotRequired[int]
    modifiedAttributeID: NotRequired[int]
    modifyingAttributeID: NotRequired[int]
    operation: NotRequired[dogmaEffects_DogmaEffectsModifierInfo_Operation]
    skillTypeID: NotRequired[int]


class DogmaEffectsRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    disallowAutoRepeat: bool
    dischargeAttributeID: NotRequired[int]
    displayName: NotRequired[Localized]
    distribution: NotRequired[dogmaEffects_Distribution]
    durationAttributeID: NotRequired[int]
    effectCategoryID: dogmaEffects_EffectCategoryID
    effectID: int
    electronicChance: bool
    falloffAttributeID: NotRequired[int]
    fittingUsageChanceAttributeID: NotRequired[int]
    guid: NotRequired[str]
    iconID: NotRequired[int]
    isAssistance: bool
    isOffensive: bool
    isWarpSafe: bool
    modifierInfo: NotRequired[list[dogmaEffects_DogmaEffectsModifierInfo]]
    name: str
    npcActivationChanceAttributeID: NotRequired[int]
    npcUsageChanceAttributeID: NotRequired[int]
    propulsionChance: bool
    published: bool
    rangeAttributeID: NotRequired[int]
    rangeChance: bool
    resistanceAttributeID: NotRequired[int]
    trackingSpeedAttributeID: NotRequired[int]


class DogmaUnitsRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    displayName: NotRequired[Localized]
    name: str
    unitID: int


class DungeonsRecord(TypedDict):
    """Generated schema object."""

    allowedShipsList: list[int]
    archetypeID: int
    description: NotRequired[Localized]
    dungeonID: int
    factionID: NotRequired[int]
    gameplayDescription: NotRequired[Localized]
    name: Localized


class dynamicItemAttributes_DynamicItemAttributesAttributeIDs(TypedDict):
    """Generated schema object."""

    attributeID: int
    highIsGood: NotRequired[bool]
    max: int | float
    min: int | float


class dynamicItemAttributes_DynamicItemAttributesInputOutputMapping(TypedDict):
    """Generated schema object."""

    applicableTypes: list[int]
    resultingType: int


class DynamicItemAttributesRecord(TypedDict):
    """Generated schema object."""

    attributeIDs: list[dynamicItemAttributes_DynamicItemAttributesAttributeIDs]
    inputOutputMapping: list[
        dynamicItemAttributes_DynamicItemAttributesInputOutputMapping
    ]
    typeID: int


class epicArcs_EpicArcsMissions(TypedDict):
    """Generated schema object."""

    agentID: int
    failMissionID: NotRequired[int]
    missionID: int
    nextMissions: NotRequired[list[int]]


class EpicArcsRecord(TypedDict):
    """Generated schema object."""

    arcRestartInterval: int
    epicArcID: int
    factionID: NotRequired[int]
    iconID: NotRequired[int]
    missions: list[epicArcs_EpicArcsMissions]
    name: Localized


class expertSystems_ExpertSystemsSkillsGranted(TypedDict):
    """Generated schema object."""

    level: int
    typeID: int


class ExpertSystemsRecord(TypedDict):
    """Generated schema object."""

    associatedShipTypes: NotRequired[list[int]]
    durationDays: int
    hidden: bool
    internalName: str
    retired: bool
    skillsGranted: list[expertSystems_ExpertSystemsSkillsGranted]
    typeID: int


class FactionsRecord(TypedDict):
    """Generated schema object."""

    corporationID: NotRequired[int]
    description: NotRequired[Localized]
    factionID: int
    flatLogo: NotRequired[str]
    flatLogoWithName: NotRequired[str]
    iconID: int
    memberRaces: list[int]
    militiaCorporationID: NotRequired[int]
    name: Localized
    shortDescription: NotRequired[Localized]
    sizeFactor: int | float
    solarSystemID: int
    uniqueName: bool


class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot0(TypedDict):
    """Generated schema object."""

    abilityID: int


class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot1(TypedDict):
    """Generated schema object."""

    abilityID: int
    cooldownSeconds: int


class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2(TypedDict):
    """Generated schema object."""

    abilityID: int
    charges: NotRequired[
        fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2Charges
    ]


class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2Charges(TypedDict):
    """Generated schema object."""

    chargeCount: int
    rearmTimeSeconds: int


class FighterAbilitiesByTypeRecord(TypedDict):
    """Generated schema object."""

    abilitySlot0: fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot0
    abilitySlot1: fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot1
    abilitySlot2: NotRequired[fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2]
    typeID: int


class FighterAbilitiesRecord(TypedDict):
    """Generated schema object."""

    disallowInHighSec: bool
    disallowInLowSec: bool
    displayName: Localized
    fighterAbilityID: int
    iconID: int
    targetMode: str
    tooltipText: NotRequired[Localized]
    turretGraphicID: NotRequired[int]


class freelanceJobSchemas_Boolean(TypedDict):
    """Generated schema object."""

    choiceLabel: Localized
    default: bool
    description: Localized
    iconID: str
    optionFalse: freelanceJobSchemas_Option
    optionTrue: freelanceJobSchemas_Option
    title: Localized


class freelanceJobSchemas_DeliveryLocation(TypedDict):
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    maxEntries: int
    title: Localized
    unsetDescription: NotRequired[Localized]


class freelanceJobSchemas_InventoryType(TypedDict):
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    title: Localized
    unsetDescription: NotRequired[Localized]


class freelanceJobSchemas_ItemDelivery(TypedDict):
    """Generated schema object."""

    deliveryLocation: freelanceJobSchemas_DeliveryLocation
    description: Localized
    iconID: str
    inventoryType: freelanceJobSchemas_InventoryType
    title: Localized


class freelanceJobSchemas_Limit(TypedDict):
    """Generated schema object."""

    description: Localized
    iconID: str
    title: Localized
    unsetDescription: Localized


class freelanceJobSchemas_Matcher(TypedDict):
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    maxEntries: int
    optional: bool
    title: Localized
    type: str
    unsetDescription: NotRequired[Localized]


class freelanceJobSchemas_Multiplier(TypedDict):
    """Generated schema object."""

    defaultValue: NotRequired[int | float]
    description: Localized
    iconID: str
    maxValue: int | float
    minValue: int | float
    title: Localized
    unsetDescription: Localized


class freelanceJobSchemas_Option(TypedDict):
    """Generated schema object."""

    description: Localized
    title: Localized


class freelanceJobSchemas_Parameter(TypedDict):
    """Generated schema object."""

    boolean: NotRequired[freelanceJobSchemas_Boolean]
    itemDelivery: NotRequired[freelanceJobSchemas_ItemDelivery]
    key: str
    matcher: NotRequired[freelanceJobSchemas_Matcher]


class freelanceJobSchemas_Schema(TypedDict):
    """Generated schema object."""

    contentTags: list[str]
    contributionMultiplier: NotRequired[freelanceJobSchemas_Multiplier]
    description: Localized
    iconID: str
    maxContributionsPerParticipant: NotRequired[freelanceJobSchemas_Limit]
    maxProgressPerContribution: NotRequired[freelanceJobSchemas_Limit]
    name: str
    parameters: list[freelanceJobSchemas_Parameter]
    progressDescription: Localized
    rewardDescription: Localized
    targetDescription: Localized
    title: Localized


class FreelanceJobSchemasRecord(TypedDict):
    """Generated schema object."""

    major: int
    schemas: list[freelanceJobSchemas_Schema]


class graphicMaterialSets_Color(TypedDict):
    """Generated schema object."""

    a: int | float
    b: int | float
    g: int | float
    r: int | float


class GraphicMaterialSetsRecord(TypedDict):
    """Generated schema object."""

    colorHull: NotRequired[graphicMaterialSets_Color]
    colorPrimary: NotRequired[graphicMaterialSets_Color]
    colorSecondary: NotRequired[graphicMaterialSets_Color]
    colorWindow: NotRequired[graphicMaterialSets_Color]
    custommaterial1: NotRequired[str]
    custommaterial2: NotRequired[str]
    description: NotRequired[str]
    material1: NotRequired[str]
    material2: NotRequired[str]
    material3: NotRequired[str]
    material4: NotRequired[str]
    materialSetID: int
    resPathInsert: NotRequired[str]
    sofFactionName: NotRequired[str]
    sofPatternName: NotRequired[str]
    sofRaceHint: NotRequired[str]


class GraphicsRecord(TypedDict):
    """Generated schema object."""

    graphicFile: NotRequired[str]
    graphicID: int
    iconFolder: NotRequired[str]
    sofFactionName: NotRequired[str]
    sofHullName: NotRequired[str]
    sofLayout: NotRequired[list[str]]
    sofMaterialSetID: NotRequired[int]
    sofRaceName: NotRequired[str]


class GroupsRecord(TypedDict):
    """Generated schema object."""

    anchorable: NotRequired[bool]
    anchored: NotRequired[bool]
    categoryID: int
    fittableNonSingleton: NotRequired[bool]
    groupID: int
    iconID: NotRequired[int]
    name: Localized
    published: NotRequired[bool]
    useBasePrice: NotRequired[bool]


class IconsRecord(TypedDict):
    """Generated schema object."""

    iconFile: NotRequired[str]
    iconID: int


class IndustryActivitiesRecord(TypedDict):
    """Generated schema object."""

    activityID: int
    description: str
    name: str


class industryAssemblyLines_IndustryAssemblyLinesDetailsPerCategory(TypedDict):
    """Generated schema object."""

    categoryID: int
    costMultiplier: NotRequired[int | float]
    materialMultiplier: int | float
    timeMultiplier: int | float


class industryAssemblyLines_IndustryAssemblyLinesDetailsPerGroup(TypedDict):
    """Generated schema object."""

    costMultiplier: NotRequired[int | float]
    groupID: int
    materialMultiplier: int | float
    timeMultiplier: int | float


class industryAssemblyLines_IndustryAssemblyLinesDetailsPerTypeList(TypedDict):
    """Generated schema object."""

    materialMultiplier: int | float
    timeMultiplier: int | float
    typeListID: int


class IndustryAssemblyLinesRecord(TypedDict):
    """Generated schema object."""

    activityID: int
    assemblyLineID: int
    baseCostMultiplier: NotRequired[int | float]
    baseMaterialMultiplier: int | float
    baseTimeMultiplier: int | float
    description: NotRequired[str]
    detailsPerCategory: list[
        industryAssemblyLines_IndustryAssemblyLinesDetailsPerCategory
    ]
    detailsPerGroup: list[industryAssemblyLines_IndustryAssemblyLinesDetailsPerGroup]
    detailsPerTypeList: NotRequired[
        list[industryAssemblyLines_IndustryAssemblyLinesDetailsPerTypeList]
    ]
    name: str


class industryInstallationTypes_IndustryInstallationTypesAssemblyLines(TypedDict):
    """Generated schema object."""

    assemblyLineID: int


class IndustryInstallationTypesRecord(TypedDict):
    """Generated schema object."""

    assemblyLines: list[
        industryInstallationTypes_IndustryInstallationTypesAssemblyLines
    ]
    typeID: int


class industryModifierSources_Activity(TypedDict):
    """Generated schema object."""

    cost: NotRequired[list[industryModifierSources_Modifier]]
    time: NotRequired[list[industryModifierSources_Modifier]]


class industryModifierSources_FilteredModifier(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int
    filterID: NotRequired[int]


class industryModifierSources_ManufacturingActivity(TypedDict):
    """Generated schema object."""

    cost: NotRequired[list[industryModifierSources_Modifier]]
    material: NotRequired[list[industryModifierSources_FilteredModifier]]
    time: NotRequired[list[industryModifierSources_FilteredModifier]]


class industryModifierSources_Modifier(TypedDict):
    """Generated schema object."""

    dogmaAttributeID: int


class industryModifierSources_ReactionActivity(TypedDict):
    """Generated schema object."""

    material: list[industryModifierSources_FilteredModifier]
    time: list[industryModifierSources_FilteredModifier]


class IndustryModifierSourcesRecord(TypedDict):
    """Generated schema object."""

    copying: NotRequired[industryModifierSources_Activity]
    invention: NotRequired[industryModifierSources_Activity]
    manufacturing: NotRequired[industryModifierSources_ManufacturingActivity]
    reaction: NotRequired[industryModifierSources_ReactionActivity]
    researchMaterial: NotRequired[industryModifierSources_Activity]
    researchTime: NotRequired[industryModifierSources_Activity]
    typeID: int


class IndustryTargetFiltersRecord(TypedDict):
    """Generated schema object."""

    categoryIDs: list[int]
    groupIDs: list[int]
    name: str
    targetFilterID: int


class landmarks_LandmarksPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class LandmarksRecord(TypedDict):
    """Generated schema object."""

    description: Localized
    iconID: NotRequired[int]
    landmarkID: int
    locationID: NotRequired[int]
    name: Localized
    position: landmarks_LandmarksPosition


class linkWithShip_LinkWithShipDbuffs(TypedDict):
    """Generated schema object."""

    dbuffID: int
    value: int | float


class LinkWithShipRecord(TypedDict):
    """Generated schema object."""

    applyPvpFlag: NotRequired[bool]
    canRelink: NotRequired[bool]
    characterEnergyCost: NotRequired[int | float]
    dbuffPostLinkDuration: NotRequired[int]
    dbuffs: NotRequired[list[linkWithShip_LinkWithShipDbuffs]]
    generateCynoInhibitor: NotRequired[bool]
    keepDbuffDurationOnLinkBreak: NotRequired[bool]
    linkDuration: NotRequired[int]
    linkEffectGraphicIDOverride: NotRequired[int]
    linkableShipTypeListID: NotRequired[int]
    maxLinkRange: NotRequired[int]
    omegaOnly: NotRequired[bool]
    solarsystemInterferenceCost: NotRequired[int | float]
    typeID: int


class mapAsteroidBelts_MapAsteroidBeltsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class mapAsteroidBelts_MapAsteroidBeltsStatistics(TypedDict):
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: NotRequired[int | float]
    orbitPeriod: int | float
    orbitRadius: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: int | float
    temperature: int | float


class MapAsteroidBeltsRecord(TypedDict):
    """Generated schema object."""

    asteroidBeltID: int
    celestialIndex: int
    orbitID: int
    orbitIndex: int
    position: mapAsteroidBelts_MapAsteroidBeltsPosition
    radius: NotRequired[int | float]
    solarSystemID: int
    statistics: NotRequired[mapAsteroidBelts_MapAsteroidBeltsStatistics]
    typeID: int
    uniqueName: NotRequired[Localized]


class mapConstellations_MapConstellationsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class MapConstellationsRecord(TypedDict):
    """Generated schema object."""

    constellationID: int
    factionID: NotRequired[int]
    name: Localized
    position: mapConstellations_MapConstellationsPosition
    regionID: int
    solarSystemIDs: list[int]
    wormholeClassID: NotRequired[int]


class mapMoons_MapMoonsAttributes(TypedDict):
    """Generated schema object."""

    heightMap1: int
    heightMap2: int
    shaderPreset: int


class mapMoons_MapMoonsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class mapMoons_MapMoonsStatistics(TypedDict):
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: NotRequired[int | float]
    orbitPeriod: int | float
    orbitRadius: int | float
    pressure: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: int | float
    temperature: int | float


class MapMoonsRecord(TypedDict):
    """Generated schema object."""

    attributes: mapMoons_MapMoonsAttributes
    celestialIndex: int
    moonID: int
    npcStationIDs: NotRequired[list[int]]
    orbitID: int
    orbitIndex: int
    position: mapMoons_MapMoonsPosition
    radius: int | float
    solarSystemID: int
    statistics: NotRequired[mapMoons_MapMoonsStatistics]
    typeID: int
    uniqueName: NotRequired[Localized]


class mapPlanets_MapPlanetsAttributes(TypedDict):
    """Generated schema object."""

    heightMap1: int
    heightMap2: int
    population: bool
    shaderPreset: int


class mapPlanets_MapPlanetsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class mapPlanets_MapPlanetsStatistics(TypedDict):
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: NotRequired[int | float]
    orbitPeriod: NotRequired[int | float]
    orbitRadius: NotRequired[int | float]
    pressure: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: NotRequired[int | float]
    temperature: int | float


class MapPlanetsRecord(TypedDict):
    """Generated schema object."""

    asteroidBeltIDs: NotRequired[list[int]]
    attributes: mapPlanets_MapPlanetsAttributes
    celestialIndex: int
    moonIDs: NotRequired[list[int]]
    npcStationIDs: NotRequired[list[int]]
    orbitID: int
    planetID: int
    position: mapPlanets_MapPlanetsPosition
    radius: int
    solarSystemID: int
    statistics: mapPlanets_MapPlanetsStatistics
    typeID: int
    uniqueName: NotRequired[Localized]


class mapRegions_MapRegionsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class MapRegionsRecord(TypedDict):
    """Generated schema object."""

    constellationIDs: list[int]
    description: NotRequired[Localized]
    factionID: NotRequired[int]
    name: Localized
    nebulaID: int
    position: mapRegions_MapRegionsPosition
    regionID: int
    wormholeClassID: NotRequired[int]


class mapSecondarySuns_MapSecondarySunsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class MapSecondarySunsRecord(TypedDict):
    """Generated schema object."""

    effectBeaconTypeID: int
    position: mapSecondarySuns_MapSecondarySunsPosition
    solarSystemID: int
    sunID: int
    typeID: int


class mapSolarSystems_MapSolarSystemsPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class mapSolarSystems_MapSolarSystemsPosition2D(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float


class MapSolarSystemsRecord(TypedDict):
    """Generated schema object."""

    border: NotRequired[bool]
    constellationID: int
    corridor: NotRequired[bool]
    disallowedAnchorCategories: NotRequired[list[int]]
    disallowedAnchorGroups: NotRequired[list[int]]
    factionID: NotRequired[int]
    fringe: NotRequired[bool]
    hub: NotRequired[bool]
    international: NotRequired[bool]
    luminosity: NotRequired[int | float]
    name: Localized
    planetIDs: list[int]
    position: mapSolarSystems_MapSolarSystemsPosition
    position2D: NotRequired[mapSolarSystems_MapSolarSystemsPosition2D]
    radius: int | float
    regionID: int
    regional: NotRequired[bool]
    securityClass: NotRequired[str]
    securityStatus: int | float
    solarSystemID: int
    starID: NotRequired[int]
    stargateIDs: list[int]
    visualEffect: NotRequired[str]
    wormholeClassID: NotRequired[int]


class mapStargates_MapStargatesDestination(TypedDict):
    """Generated schema object."""

    solarSystemID: int
    stargateID: int


class mapStargates_MapStargatesPosition(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class MapStargatesRecord(TypedDict):
    """Generated schema object."""

    destination: mapStargates_MapStargatesDestination
    position: mapStargates_MapStargatesPosition
    solarSystemID: int
    stargateID: int
    typeID: int


class mapStars_MapStarsStatistics(TypedDict):
    """Generated schema object."""

    age: int | float
    life: int | float
    luminosity: int | float
    spectralClass: str
    temperature: int | float


class MapStarsRecord(TypedDict):
    """Generated schema object."""

    radius: int
    solarSystemID: int
    starID: int
    statistics: NotRequired[mapStars_MapStarsStatistics]
    typeID: int


class MarketGroupsRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    hasTypes: bool
    iconID: NotRequired[int]
    marketGroupID: int
    name: Localized
    parentGroupID: NotRequired[int]


class masteries_MasteriesLevels(TypedDict):
    """Generated schema object."""

    certificateIDs: list[int]
    level: int


class MasteriesRecord(TypedDict):
    """Generated schema object."""

    levels: list[masteries_MasteriesLevels]
    typeID: int


class MercenaryTacticalOperationsRecord(TypedDict):
    """Generated schema object."""

    anarchyImpact: int
    description: Localized
    developmentImpact: int
    dungeonID: int
    infomorphBonus: int
    name: Localized


class metaGroups_MetaGroupsColor(TypedDict):
    """Generated schema object."""

    b: int | float
    g: int | float
    r: int | float


class MetaGroupsRecord(TypedDict):
    """Generated schema object."""

    color: NotRequired[metaGroups_MetaGroupsColor]
    description: NotRequired[Localized]
    iconID: NotRequired[int]
    iconSuffix: NotRequired[str]
    metaGroupID: int
    name: Localized


class MetenoxMoonDrillRecord(TypedDict):
    """Generated schema object."""

    miningCycleTime: NotRequired[int]
    miningEfficiency: NotRequired[int | float]
    reagentsConsumedPerCycle: NotRequired[int]
    typeID: int


class militaryCampaignObjectives_Annotations(TypedDict):
    """Generated schema object."""

    requiredEnlistmentWithFactionID: NotRequired[int]
    restrictionTooltip: NotRequired[Localized]
    warning1: NotRequired[Localized]
    warning2: NotRequired[Localized]
    warning3: NotRequired[Localized]
    warning4: NotRequired[Localized]
    warning5: NotRequired[Localized]
    warning6: NotRequired[Localized]


class militaryCampaignObjectives_Configuration(TypedDict):
    """Generated schema object."""

    name: str
    parameters: list[militaryCampaignObjectives_Parameter]


class militaryCampaignObjectives_Matcher(TypedDict):
    """Generated schema object."""

    values: list[militaryCampaignObjectives_MatcherValues]


class militaryCampaignObjectives_MatcherValues(TypedDict):
    """Generated schema object."""

    valueType: str
    values: NotRequired[list[str]]


class militaryCampaignObjectives_Parameter(TypedDict):
    """Generated schema object."""

    key: str
    matcher: NotRequired[militaryCampaignObjectives_Matcher]


class militaryCampaignObjectives_Reward(TypedDict):
    """Generated schema object."""

    amountPerInterval: int
    issuer: Issuer
    progressInterval: int


class militaryCampaignObjectives_Rewards(TypedDict):
    """Generated schema object."""

    isk: NotRequired[militaryCampaignObjectives_Reward]
    lp: NotRequired[militaryCampaignObjectives_Reward]
    standing: NotRequired[militaryCampaignObjectives_Standing]


class militaryCampaignObjectives_Standing(TypedDict):
    """Generated schema object."""

    gainPercentPerInterval: int | float
    issuer: Issuer
    progressInterval: int


class MilitaryCampaignObjectivesRecord(TypedDict):
    """Generated schema object."""

    annotations: militaryCampaignObjectives_Annotations
    campaignID: str
    careerPath: str
    contentTags: list[str]
    contributionMethodConfiguration: militaryCampaignObjectives_Configuration
    issuer: Issuer
    maxProgressPerParticipant: int
    objectiveID: str
    presentingCharacterID: int
    rewards: militaryCampaignObjectives_Rewards
    subtitle: Localized
    targetProgress: int
    title: Localized


class militaryCampaigns_Annotations(TypedDict):
    """Generated schema object."""

    achievementUUID: NotRequired[str]
    aoCampaignCardButtonImage: NotRequired[str]
    backgroundVideoLoop: NotRequired[str]
    briefingBackground: NotRequired[str]
    briefingFailureDescription: NotRequired[Localized]
    briefingFailureHeader: NotRequired[Localized]
    briefingFinalWords: NotRequired[Localized]
    briefingForeground: NotRequired[str]
    briefingGoalDescription: NotRequired[Localized]
    briefingHeader: NotRequired[Localized]
    briefingMiddleground: NotRequired[str]
    briefingSuccessDescription: NotRequired[Localized]
    briefingSuccessHeader: NotRequired[Localized]
    campaignSet: NotRequired[str]
    dashboardAmbientBackground: NotRequired[str]
    dashboardBackground: NotRequired[str]
    dashboardForeground: NotRequired[str]
    dashboardMiddleground: NotRequired[str]
    finishedCampaignEnded: NotRequired[Localized]
    finishedFailureDescription: NotRequired[Localized]
    finishedResolutionStateFailure: NotRequired[Localized]
    finishedResolutionStateSuccess: NotRequired[Localized]
    finishedSuccessDescription: NotRequired[Localized]
    foregroundVideoIntro: NotRequired[str]
    foregroundVideoLoop: NotRequired[str]
    foregroundVideoOutro: NotRequired[str]
    infoLabel: NotRequired[Localized]
    infoLabelHint: NotRequired[Localized]
    mapFocusEntityID: NotRequired[int]
    mapHeader: NotRequired[Localized]
    mapSection1Paragraph: NotRequired[Localized]
    mapSection1Title: NotRequired[Localized]
    mapSection2Paragraph: NotRequired[Localized]
    mapSection2Title: NotRequired[Localized]
    mapSection3Paragraph: NotRequired[Localized]
    mapSection3Title: NotRequired[Localized]
    mapSubheader: NotRequired[Localized]
    mapTitle: NotRequired[Localized]
    middlegroundVideoIntro: NotRequired[str]
    middlegroundVideoLoop: NotRequired[str]
    middlegroundVideoOutro: NotRequired[str]
    presentingCharacterName: NotRequired[Localized]
    presentingCharacterSubtitle: NotRequired[Localized]
    presentingCharacterTexturePath: NotRequired[str]
    race: NotRequired[str]
    themePack: NotRequired[str]
    towCampaignCardButtonImage: NotRequired[str]
    uiIndex: NotRequired[int]


class MilitaryCampaignsRecord(TypedDict):
    """Generated schema object."""

    annotations: militaryCampaigns_Annotations
    campaignID: str
    issuer: Issuer
    subtitle: Localized
    targetProgress: int
    title: Localized


class missions_MissionsCourierMission(TypedDict):
    """Generated schema object."""

    objectiveQuantity: NotRequired[int]
    objectiveSingleton: NotRequired[bool]
    objectiveTypeID: int


class missions_MissionsExtraStandings(TypedDict):
    """Generated schema object."""

    factionID: int
    standing: int | float


class missions_MissionsKillMission(TypedDict):
    """Generated schema object."""

    dropItemInMissionContainer: NotRequired[int]
    dungeonID: NotRequired[int]
    objectiveQuantity: NotRequired[int]
    objectiveTypeID: NotRequired[int]


class missions_MissionsMessages(TypedDict):
    """Generated schema object."""

    kind: missions_MissionsMessages_Kind
    text: Localized


class missions_MissionsMissionRewards(TypedDict):
    """Generated schema object."""

    bonusReward: NotRequired[missions_MissionsMissionRewardsBonusReward]
    bonusTimeInterval: NotRequired[int]
    reward: NotRequired[missions_MissionsMissionRewardsReward]


class missions_MissionsMissionRewardsBonusReward(TypedDict):
    """Generated schema object."""

    rewardQuantity: NotRequired[int]
    rewardTypeID: NotRequired[int]


class missions_MissionsMissionRewardsReward(TypedDict):
    """Generated schema object."""

    rewardQuantity: NotRequired[int]
    rewardTypeID: NotRequired[int]


class MissionsRecord(TypedDict):
    """Generated schema object."""

    agentTypeID: NotRequired[int]
    corporationID: NotRequired[int]
    courierMission: NotRequired[missions_MissionsCourierMission]
    expirationTime: NotRequired[int]
    extraStandings: NotRequired[list[missions_MissionsExtraStandings]]
    factionID: NotRequired[int]
    hasStandingRewards: NotRequired[bool]
    initialAgentGiftQuantity: NotRequired[int]
    initialAgentGiftTypeID: NotRequired[int]
    killMission: NotRequired[missions_MissionsKillMission]
    messages: NotRequired[list[missions_MissionsMessages]]
    missionID: int
    missionRewards: NotRequired[missions_MissionsMissionRewards]
    name: Localized


class NotificationTypesRecord(TypedDict):
    """Generated schema object."""

    displayName: NotRequired[Localized]
    internalName: str
    notificationTypeID: int


class npcCharacters_NpcCharactersAgent(TypedDict):
    """Generated schema object."""

    agentTypeID: int
    divisionID: int
    isLocator: bool
    level: int


class npcCharacters_NpcCharactersSkills(TypedDict):
    """Generated schema object."""

    typeID: int


class NpcCharactersRecord(TypedDict):
    """Generated schema object."""

    agent: NotRequired[npcCharacters_NpcCharactersAgent]
    ancestryID: NotRequired[int]
    bloodlineID: int
    careerID: NotRequired[int]
    ceo: bool
    characterID: int
    corporationID: int
    description: NotRequired[str]
    gender: bool
    locationID: NotRequired[int]
    name: Localized
    raceID: int
    schoolID: NotRequired[int]
    skills: NotRequired[list[npcCharacters_NpcCharactersSkills]]
    specialityID: NotRequired[int]
    startDate: NotRequired[str]
    uniqueName: bool


class NpcCorporationDivisionsRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    displayName: NotRequired[str]
    divisionID: int
    internalName: str
    leaderTypeName: Localized
    name: Localized


class npcCorporations_NpcCorporationsCorporationTrades(TypedDict):
    """Generated schema object."""

    typeID: int
    value: int | float


class npcCorporations_NpcCorporationsDivisions(TypedDict):
    """Generated schema object."""

    divisionID: int
    divisionNumber: int
    leaderID: int
    size: NotRequired[int]


class npcCorporations_NpcCorporationsExchangeRates(TypedDict):
    """Generated schema object."""

    corporationID: int
    rate: int | float


class npcCorporations_NpcCorporationsInvestors(TypedDict):
    """Generated schema object."""

    corporationID: int
    shares: int


class NpcCorporationsRecord(TypedDict):
    """Generated schema object."""

    allowedMemberRaces: NotRequired[list[int]]
    ceoID: NotRequired[int]
    corporationID: int
    corporationTrades: NotRequired[
        list[npcCorporations_NpcCorporationsCorporationTrades]
    ]
    deleted: bool
    description: NotRequired[Localized]
    divisions: NotRequired[list[npcCorporations_NpcCorporationsDivisions]]
    enemyID: NotRequired[int]
    exchangeRates: NotRequired[list[npcCorporations_NpcCorporationsExchangeRates]]
    extent: npcCorporations_Extent
    factionID: NotRequired[int]
    friendID: NotRequired[int]
    hasPlayerPersonnelManager: bool
    iconID: NotRequired[int]
    initialPrice: int
    investors: NotRequired[list[npcCorporations_NpcCorporationsInvestors]]
    lpOfferTables: NotRequired[list[int]]
    mainActivityID: NotRequired[int]
    memberLimit: int
    minSecurity: int | float
    minimumJoinStanding: int
    name: Localized
    raceID: NotRequired[int]
    secondaryActivityID: NotRequired[int]
    sendCharTerminationMessage: bool
    shares: int
    size: npcCorporations_Size
    sizeFactor: NotRequired[int | float]
    solarSystemID: NotRequired[int]
    stationID: NotRequired[int]
    taxRate: int | float
    tickerName: str
    uniqueName: bool


class npcStations_Position(TypedDict):
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


class NpcStationsRecord(TypedDict):
    """Generated schema object."""

    celestialIndex: NotRequired[int]
    operationID: int
    orbitID: int
    orbitIndex: NotRequired[int]
    ownerID: int
    position: npcStations_Position
    reprocessingEfficiency: int | float
    reprocessingHangarFlag: int
    reprocessingStationsTake: int | float
    solarSystemID: int
    stationID: int
    typeID: int
    useOperationName: bool


class planetResources_Reagent(TypedDict):
    """Generated schema object."""

    amount_per_cycle: int
    cycle_period: int
    secured_capacity: int
    type_id: int
    unsecured_capacity: int


class PlanetResourcesRecord(TypedDict):
    """Generated schema object."""

    celestialID: int
    power: int
    reagent: NotRequired[planetResources_Reagent]
    workforce: NotRequired[int]


class planetSchematics_PlanetSchematicsTypes(TypedDict):
    """Generated schema object."""

    isInput: bool
    quantity: int
    typeID: int


class PlanetSchematicsRecord(TypedDict):
    """Generated schema object."""

    cycleTime: int
    name: Localized
    pins: list[int]
    schematicID: int
    types: list[planetSchematics_PlanetSchematicsTypes]


class proximityTrap_ProximityTrapDbuffs(TypedDict):
    """Generated schema object."""

    dbuffID: int
    value: int | float


class ProximityTrapRecord(TypedDict):
    """Generated schema object."""

    dbuffDuration: NotRequired[int]
    dbuffs: NotRequired[list[proximityTrap_ProximityTrapDbuffs]]
    forceDecloakDuration: NotRequired[int]
    resetDelay: NotRequired[int]
    showPerimeterLights: NotRequired[bool]
    triggerDelay: NotRequired[int]
    triggerFilterTypeListID: NotRequired[int]
    triggerRange: NotRequired[int]
    typeID: int


class races_RacesSkills(TypedDict):
    """Generated schema object."""

    level: int
    typeID: int


class RacesRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    iconID: NotRequired[int]
    name: Localized
    raceID: int
    shipTypeID: NotRequired[int]
    skills: NotRequired[list[races_RacesSkills]]


class SchemaChangelogRecord(TypedDict):
    """Generated schema object."""

    afterBuildNumber: int
    date: str
    tables: list[_schemaChangelog_ChangedTable]


class SchoolMapRecord(TypedDict):
    """Generated schema object."""

    schoolID: int
    schoolMapID: int
    solarSystemID: int


class SchoolsRecord(TypedDict):
    """Generated schema object."""

    careerAgents: NotRequired[list[int]]
    careerID: int
    characterDescription: NotRequired[Localized]
    corporationID: int
    description: NotRequired[Localized]
    iconID: NotRequired[int]
    isStarterSpaceSchool: NotRequired[bool]
    name: Localized
    raceID: int
    schoolID: int
    startingStations: NotRequired[list[int]]
    title: NotRequired[Localized]


class SdeRecord(TypedDict):
    """Generated schema object."""

    buildNumber: int
    key: str
    releaseDate: str


class ShipTreeElementsRecord(TypedDict):
    """Generated schema object."""

    description: Localized
    elementID: int
    icon: str
    name: Localized


class shipTreeFactions_ShipTreeFactionsElements(TypedDict):
    """Generated schema object."""

    elementID: int
    position: int


class ShipTreeFactionsRecord(TypedDict):
    """Generated schema object."""

    description: Localized
    elements: list[shipTreeFactions_ShipTreeFactionsElements]
    factionID: int
    icon: str


class shipTreeGroups_ShipTreeGroupsElements(TypedDict):
    """Generated schema object."""

    elementID: int
    position: int


class shipTreeGroups_ShipTreeGroupsPreReqSkills(TypedDict):
    """Generated schema object."""

    factionID: int
    skills: list[shipTreeGroups_ShipTreeGroupsPreReqSkillsSkills]


class shipTreeGroups_ShipTreeGroupsPreReqSkillsSkills(TypedDict):
    """Generated schema object."""

    display: bool
    level: int
    skillTypeID: int


class ShipTreeGroupsRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    elements: list[shipTreeGroups_ShipTreeGroupsElements]
    groupID: int
    icon: str
    iconLarge: str
    iconSmall: str
    iconSmallNPC: str
    name: Localized
    preReqSkills: list[shipTreeGroups_ShipTreeGroupsPreReqSkills]


class skillPlans_SkillPlansMilestones(TypedDict):
    """Generated schema object."""

    level: NotRequired[int]
    typeID: int


class skillPlans_SkillPlansSkillRequirements(TypedDict):
    """Generated schema object."""

    level: int
    typeID: int


class SkillPlansRecord(TypedDict):
    """Generated schema object."""

    careerPathID: NotRequired[int]
    description: NotRequired[Localized]
    factionID: NotRequired[int]
    internalName: NotRequired[str]
    milestones: NotRequired[list[skillPlans_SkillPlansMilestones]]
    name: NotRequired[Localized]
    npcCorporationDivision: NotRequired[int]
    skillPlanID: int
    skillRequirements: list[skillPlans_SkillPlansSkillRequirements]


class SkinLicensesRecord(TypedDict):
    """Generated schema object."""

    duration: int
    isSingleUse: NotRequired[bool]
    licenseTypeID: int
    skinID: int


class SkinMaterialsRecord(TypedDict):
    """Generated schema object."""

    displayName: NotRequired[Localized]
    materialSetID: int
    skinMaterialID: int


class SkinrComponentCategoriesRecord(TypedDict):
    """Generated schema object."""

    categoryID: int
    name: str


class skinrComponentPointValues_SkinrComponentPointValuesRarities(TypedDict):
    """Generated schema object."""

    points: int
    rarityID: int


class SkinrComponentPointValuesRecord(TypedDict):
    """Generated schema object."""

    categoryID: int
    rarities: list[skinrComponentPointValues_SkinrComponentPointValuesRarities]


class SkinrComponentRaritiesRecord(TypedDict):
    """Generated schema object."""

    name: Localized
    rank: int
    rarityID: int


class skinrComponents_SkinrComponentsAssociatedTypeIDs(TypedDict):
    """Generated schema object."""

    licenseUsesGranted: int
    typeID: int


class skinrComponents_SkinrComponentsSequenceBinder(TypedDict):
    """Generated schema object."""

    count: int
    itemTypeID: int


class SkinrComponentsRecord(TypedDict):
    """Generated schema object."""

    associatedTypeIds: list[skinrComponents_SkinrComponentsAssociatedTypeIDs]
    category: int
    componentID: int
    finish: skinrComponents_Finish
    iconFile: str
    name: Localized
    projectionTypeU: str
    projectionTypeV: str
    published: NotRequired[bool]
    rarity: int
    resourceFile: str
    sequenceBinder: skinrComponents_SkinrComponentsSequenceBinder


class SkinrSlotCategoriesRecord(TypedDict):
    """Generated schema object."""

    categoryID: int
    name: str


class SkinrSlotConfigurationsRecord(TypedDict):
    """Generated schema object."""

    allowAllShips: NotRequired[bool]
    config: list[int]
    id: int
    name: str
    priority: int
    ships: NotRequired[list[int]]


class SkinrSlotNamesRecord(TypedDict):
    """Generated schema object."""

    id: int
    name: str


class SkinrSlotsRecord(TypedDict):
    """Generated schema object."""

    allowedDesignComponentCategories: list[int]
    category: int
    name: Localized
    slotID: int


class skinrSlotsToMaterials_SkinrSlotsToMaterialsSlots(TypedDict):
    """Generated schema object."""

    materialID: int
    slotID: int


class SkinrSlotsToMaterialsRecord(TypedDict):
    """Generated schema object."""

    factionID: int
    slots: list[skinrSlotsToMaterials_SkinrSlotsToMaterialsSlots]


class skinrTierThresholds_SkinrTierThresholdsTiers(TypedDict):
    """Generated schema object."""

    level: int
    maxPoints: int


class SkinrTierThresholdsRecord(TypedDict):
    """Generated schema object."""

    infoBubbleGroupID: int
    tiers: list[skinrTierThresholds_SkinrTierThresholdsTiers]


class SkinsRecord(TypedDict):
    """Generated schema object."""

    allowCCPDevs: bool
    internalName: str
    isStructureSkin: NotRequired[bool]
    skinID: int
    skinMaterialID: int
    types: list[int]
    visibleSerenity: bool
    visibleTranquility: bool


class sovereigntyUpgrades_SovereigntyUpgradesFuel(TypedDict):
    """Generated schema object."""

    hourly_upkeep: int
    startup_cost: int
    type_id: int


class SovereigntyUpgradesRecord(TypedDict):
    """Generated schema object."""

    fuel: NotRequired[sovereigntyUpgrades_SovereigntyUpgradesFuel]
    mutually_exclusive_group: str
    power_allocation: int
    power_production: int
    typeID: int
    workforce_allocation: int
    workforce_production: int


class stationOperations_StationOperationsStationTypes(TypedDict):
    """Generated schema object."""

    raceID: int
    typeID: int


class StationOperationsRecord(TypedDict):
    """Generated schema object."""

    activityID: int
    border: int | float
    corridor: int | float
    description: NotRequired[Localized]
    fringe: int | float
    hub: int | float
    manufacturingFactor: int | float
    operationID: int
    operationName: Localized
    ratio: int | float
    researchFactor: int | float
    services: list[int]
    stationTypes: NotRequired[list[stationOperations_StationOperationsStationTypes]]


class StationServicesRecord(TypedDict):
    """Generated schema object."""

    description: NotRequired[Localized]
    serviceID: int
    serviceName: Localized


class stationStandingsRestrictions_StationStandingsRestrictionsServices(TypedDict):
    """Generated schema object."""

    serviceID: int
    standing: int | float


class StationStandingsRestrictionsRecord(TypedDict):
    """Generated schema object."""

    id: int
    services: list[stationStandingsRestrictions_StationStandingsRestrictionsServices]


class systemDbuffEmitters_SystemDbuffEmittersDbuffs(TypedDict):
    """Generated schema object."""

    dbuffCollectionID: int
    value: int | float


class SystemDbuffEmittersRecord(TypedDict):
    """Generated schema object."""

    dbuffs: NotRequired[list[systemDbuffEmitters_SystemDbuffEmittersDbuffs]]
    duration: NotRequired[int]
    excludeProtected: NotRequired[bool]
    interval: NotRequired[int]
    typeID: int


class systemWideEffects_SystemWideEffectsDbuffs(TypedDict):
    """Generated schema object."""

    dbuffID: int
    value: int | float


class SystemWideEffectsRecord(TypedDict):
    """Generated schema object."""

    dbuffs: NotRequired[list[systemWideEffects_SystemWideEffectsDbuffs]]
    eligibleTypeListID: NotRequired[int]
    environmentTypeID: NotRequired[int]
    typeID: int


class TranslationLanguagesRecord(TypedDict):
    """Generated schema object."""

    language: str
    name: str


class typeBonus_Bonus(TypedDict):
    """Generated schema object."""

    bonus: NotRequired[int | float]
    bonusText: Localized
    importance: int
    unitID: NotRequired[int]


class typeBonus_TypeBonusMiscBonuses(TypedDict):
    """Generated schema object."""

    bonus: NotRequired[int | float]
    bonusText: Localized
    importance: int
    isPositive: NotRequired[bool]
    unitID: NotRequired[int]


class typeBonus_TypeBonusTypes(TypedDict):
    """Generated schema object."""

    bonuses: list[typeBonus_Bonus]
    typeID: int


class TypeBonusRecord(TypedDict):
    """Generated schema object."""

    iconID: NotRequired[int]
    miscBonuses: NotRequired[list[typeBonus_TypeBonusMiscBonuses]]
    roleBonuses: NotRequired[list[typeBonus_Bonus]]
    typeID: int
    types: NotRequired[list[typeBonus_TypeBonusTypes]]


class typeDogma_TypeDogmaDogmaAttributes(TypedDict):
    """Generated schema object."""

    attributeID: int
    value: int | float


class typeDogma_TypeDogmaDogmaEffects(TypedDict):
    """Generated schema object."""

    effectID: int
    isDefault: bool


class TypeDogmaRecord(TypedDict):
    """Generated schema object."""

    dogmaAttributes: list[typeDogma_TypeDogmaDogmaAttributes]
    dogmaEffects: list[typeDogma_TypeDogmaDogmaEffects]
    typeID: int


class typeElements_TypeElementsElements(TypedDict):
    """Generated schema object."""

    elementID: int
    position: int


class TypeElementsRecord(TypedDict):
    """Generated schema object."""

    elements: list[typeElements_TypeElementsElements]
    typeID: int


class TypeListsRecord(TypedDict):
    """Generated schema object."""

    displayDescription: NotRequired[Localized]
    displayName: NotRequired[Localized]
    excludedCategoryIDs: list[int]
    excludedGroupIDs: list[int]
    excludedTypeIDs: list[int]
    includedCategoryIDs: list[int]
    includedGroupIDs: list[int]
    includedTypeIDs: list[int]
    name: str
    typeListID: int


class typeMaterials_TypeMaterialsMaterials(TypedDict):
    """Generated schema object."""

    materialTypeID: int
    quantity: int


class typeMaterials_TypeMaterialsRandomizedMaterials(TypedDict):
    """Generated schema object."""

    materialTypeID: int
    quantityMax: int
    quantityMin: int


class TypeMaterialsRecord(TypedDict):
    """Generated schema object."""

    materials: list[typeMaterials_TypeMaterialsMaterials]
    randomizedMaterials: NotRequired[
        list[typeMaterials_TypeMaterialsRandomizedMaterials]
    ]
    typeID: int


class TypesRecord(TypedDict):
    """Generated schema object."""

    basePrice: NotRequired[int | float]
    capacity: NotRequired[int | float]
    description: NotRequired[Localized]
    factionID: NotRequired[int]
    graphicID: NotRequired[int]
    groupID: int
    iconID: NotRequired[int]
    isDynamicType: NotRequired[bool]
    isRepackable: NotRequired[bool]
    marketGroupID: NotRequired[int]
    mass: NotRequired[int | float]
    metaGroupID: NotRequired[int]
    metaLevel: NotRequired[int]
    name: Localized
    packagedVolume: NotRequired[int | float]
    portionSize: NotRequired[int]
    published: NotRequired[bool]
    raceID: NotRequired[int]
    radius: NotRequired[int | float]
    shipTreeGroupID: NotRequired[int]
    soundID: NotRequired[int]
    techLevel: NotRequired[int]
    typeID: int
    variationParentTypeID: NotRequired[int]
    volume: NotRequired[int | float]


# Enums and literal aliases


class dogmaAttributes_DataType(IntEnum):
    """Named upstream enum values."""

    instanceBoolean = 0
    instanceInteger = 1
    instanceFloat = 2
    typeBoolean = 3
    typeInteger = 4
    typeFloat = 5
    instanceFloatCharge = 6
    typeHex = 7
    typeDamage = 8
    typeMirror = 9
    typeAttributeId = 10
    typeTypeId = 11
    typeGroupId = 12
    typeTypeListId = 13


class dogmaEffects_Distribution(IntEnum):
    """Named upstream enum values."""

    local = 0
    twosome = 1
    bubble = 2
    systemWide = 3


class dogmaEffects_DogmaEffectsModifierInfo_Operation(IntEnum):
    """Named upstream enum values."""

    preAssignment = -1
    preMul = 0
    preDiv = 1
    modAdd = 2
    modSub = 3
    postMul = 4
    postDiv = 5
    postPercent = 6
    postAssignment = 7
    specialSkillOp = 9


class dogmaEffects_EffectCategoryID(IntEnum):
    """Named upstream enum values."""

    passive = 0
    activation = 1
    target = 2
    area = 3
    online = 4
    overload = 5
    dungeon = 6
    system = 7


dogmaEffects_DogmaEffectsModifierInfo_Domain = Literal[
    "shipID",
    "charID",
    "targetID",
    "otherID",
    "structureID",
    "itemID",
    "target",
]


dogmaEffects_DogmaEffectsModifierInfo_Func = Literal[
    "ItemModifier",
    "LocationRequiredSkillModifier",
    "OwnerRequiredSkillModifier",
    "LocationModifier",
    "LocationGroupModifier",
    "EffectStopper",
]


missions_MissionsMessages_Kind = Literal[
    "messages.mission.failed.agentsays",
    "messages.mission.decline.charsays",
    "messages.mission.briefing",
    "messages.mission.extrainfo.body",
    "messages.mission.completed.nextmission.agentsays",
    "messages.mission.timeout.emailheader",
    "messages.mission.completed.agentsays",
    "messages.mission.declined.agentsays",
    "messages.mission.timeout.emailbody",
    "messages.mission.extrainfo.header",
    "messages.mission.offered.agentsays",
    "messages.mission.quitted.agentsays",
    "messages.mission.complete.charsays",
    "messages.mission.option2.chyarsays",
    "messages.mission.accept.charsays",
    "messages.root.agentsays",
    "messages.mission.accepted.agentsays",
    "messages.mission.offerexpired.email.body",
    "messages.mission.quit.charsays",
    "messages.mission.ask.charsays",
    "messages.mission.offerexpired.email.header",
    "messages.epicMission.journalText.chapterTitle",
    "messages.epicMission.journalText.completedMessage",
    "messages.epicMission.journalText.inProgressMessage",
    "messages.root.missioninprogress.agentsays",
    "messages.mission.option1.charsays",
    "messages.mission.option2.charsays",
    "messages.mission.option3.charsays",
    "messages.mission.option4.charsays",
]


npcCorporations_Extent = Literal[
    "C",
    "G",
    "L",
    "N",
    "R",
]


npcCorporations_Size = Literal[
    "H",
    "L",
    "M",
    "S",
    "T",
]


skinrComponents_Finish = Literal[
    "Matte",
    "Gloss",
    "Satin",
]


# Dataset key aliases


ChangesRecordKey = str

SchemaChangelogRecordKey = int

SdeRecordKey = str

AccountingEntryTypesRecordKey = int

AgentTypesRecordKey = int

AgentsInSpaceRecordKey = int

AncestriesRecordKey = int

AppliedProximityEffectsRecordKey = int

ArchetypesRecordKey = int

BloodlinesRecordKey = int

BlueprintsRecordKey = int

CategoriesRecordKey = int

CertificatesRecordKey = int

CharacterAttributesRecordKey = int

CharacterTitlesRecordKey = str

CloneGradesRecordKey = int

CompressibleTypesRecordKey = int

ContrabandTypesRecordKey = int

ControlTowerResourcesRecordKey = int

CorporationActivitiesRecordKey = int

CorporationRoleGroupsRecordKey = int

CorporationRolesRecordKey = int

DbuffCollectionsRecordKey = int

DogmaAttributeCategoriesRecordKey = int

DogmaAttributesRecordKey = int

DogmaEffectsRecordKey = int

DogmaUnitsRecordKey = int

DungeonsRecordKey = int

DynamicItemAttributesRecordKey = int

EpicArcsRecordKey = int

ExpertSystemsRecordKey = int

FactionsRecordKey = int

FighterAbilitiesRecordKey = int

FighterAbilitiesByTypeRecordKey = int

FreelanceJobSchemasRecordKey = int

GraphicMaterialSetsRecordKey = int

GraphicsRecordKey = int

GroupsRecordKey = int

IconsRecordKey = int

IndustryActivitiesRecordKey = int

IndustryAssemblyLinesRecordKey = int

IndustryInstallationTypesRecordKey = int

IndustryModifierSourcesRecordKey = int

IndustryTargetFiltersRecordKey = int

LandmarksRecordKey = int

LinkWithShipRecordKey = int

MapAsteroidBeltsRecordKey = int

MapConstellationsRecordKey = int

MapMoonsRecordKey = int

MapPlanetsRecordKey = int

MapRegionsRecordKey = int

MapSecondarySunsRecordKey = int

MapSolarSystemsRecordKey = int

MapStargatesRecordKey = int

MapStarsRecordKey = int

MarketGroupsRecordKey = int

MasteriesRecordKey = int

MercenaryTacticalOperationsRecordKey = int

MetaGroupsRecordKey = int

MetenoxMoonDrillRecordKey = int

MilitaryCampaignObjectivesRecordKey = str

MilitaryCampaignsRecordKey = str

MissionsRecordKey = int

NotificationTypesRecordKey = int

NpcCharactersRecordKey = int

NpcCorporationDivisionsRecordKey = int

NpcCorporationsRecordKey = int

NpcStationsRecordKey = int

PlanetResourcesRecordKey = int

PlanetSchematicsRecordKey = int

ProximityTrapRecordKey = int

RacesRecordKey = int

SchoolMapRecordKey = int

SchoolsRecordKey = int

ShipTreeElementsRecordKey = int

ShipTreeFactionsRecordKey = int

ShipTreeGroupsRecordKey = int

SkillPlansRecordKey = int

SkinLicensesRecordKey = int

SkinMaterialsRecordKey = int

SkinrComponentCategoriesRecordKey = int

SkinrComponentPointValuesRecordKey = int

SkinrComponentRaritiesRecordKey = int

SkinrComponentsRecordKey = int

SkinrSlotCategoriesRecordKey = int

SkinrSlotConfigurationsRecordKey = int

SkinrSlotNamesRecordKey = int

SkinrSlotsRecordKey = int

SkinrSlotsToMaterialsRecordKey = int

SkinrTierThresholdsRecordKey = int

SkinsRecordKey = int

SovereigntyUpgradesRecordKey = int

StationOperationsRecordKey = int

StationServicesRecordKey = int

StationStandingsRestrictionsRecordKey = int

SystemDbuffEmittersRecordKey = int

SystemWideEffectsRecordKey = int

TranslationLanguagesRecordKey = str

TypeBonusRecordKey = int

TypeDogmaRecordKey = int

TypeElementsRecordKey = int

TypeListsRecordKey = int

TypeMaterialsRecordKey = int

TypesRecordKey = int
