"""Generated SDE record models.

Release: 20261202T110648Z
Build: 3772124
Format: dataclass
"""

from dataclasses import dataclass
from enum import IntEnum
from typing import Literal


MISSING = sentinel("MISSING")


# Common models


@dataclass(frozen=True, slots=True, kw_only=True)
class Issuer:
    """Generated schema object."""

    allianceID: int | MISSING = MISSING
    characterID: int | MISSING = MISSING
    corporationID: int | MISSING = MISSING
    factionID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class Localized:
    """Generated schema object."""

    de: str | MISSING = MISSING
    en: str
    es: str | MISSING = MISSING
    fr: str | MISSING = MISSING
    ja: str | MISSING = MISSING
    ko: str | MISSING = MISSING
    ru: str | MISSING = MISSING
    zh: str | MISSING = MISSING


# Dataset models


@dataclass(frozen=True, slots=True, kw_only=True)
class _changes_Keys:
    """Generated schema object."""

    ints: list[int]
    strings: list[str]


@dataclass(frozen=True, slots=True, kw_only=True)
class _changes_Table:
    """Generated schema object."""

    added: _changes_Keys | MISSING = MISSING
    changed: _changes_Keys | MISSING = MISSING
    changedLocalization: _changes_Keys | MISSING = MISSING
    fileAdded: bool | MISSING = MISSING
    fileRemoved: bool | MISSING = MISSING
    fileRenamed: bool | MISSING = MISSING
    removed: _changes_Keys | MISSING = MISSING
    schemaChanged: bool | MISSING = MISSING
    table: str


@dataclass(frozen=True, slots=True, kw_only=True)
class _schemaChangelog_ChangedField:
    """Generated schema object."""

    change: str | MISSING = MISSING
    field: str
    renamedFrom: str | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class _schemaChangelog_ChangedTable:
    """Generated schema object."""

    change: str | MISSING = MISSING
    fields: list[_schemaChangelog_ChangedField]
    renamedFrom: str | MISSING = MISSING
    table: str


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountingEntryTypesRecord:
    """Generated schema object."""

    accountingEntryTypeID: int
    description: Localized | MISSING = MISSING
    internalName: str
    journalMessage: Localized | MISSING = MISSING
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class AgentsInSpaceRecord:
    """Generated schema object."""

    agentID: int
    dungeonID: int
    solarSystemID: int
    spawnPointID: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class AgentTypesRecord:
    """Generated schema object."""

    agentTypeID: int
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class AncestriesRecord:
    """Generated schema object."""

    ancestryID: int
    bloodlineID: int
    charisma: int
    description: Localized | MISSING = MISSING
    iconID: int | MISSING = MISSING
    intelligence: int
    memory: int
    name: Localized | MISSING = MISSING
    perception: int
    shortDescription: str | MISSING = MISSING
    willpower: int


@dataclass(frozen=True, slots=True, kw_only=True)
class appliedProximityEffects_AppliedProximityEffectsDbuffs:
    """Generated schema object."""

    dbuffID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class AppliedProximityEffectsRecord:
    """Generated schema object."""

    dbuffs: list[appliedProximityEffects_AppliedProximityEffectsDbuffs] | MISSING = (
        MISSING
    )
    delaySeconds: int | MISSING = MISSING
    radius: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ArchetypesRecord:
    """Generated schema object."""

    archetypeID: int
    description: Localized | MISSING = MISSING
    title: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class BloodlinesRecord:
    """Generated schema object."""

    bloodlineID: int
    charisma: int
    corporationID: int
    description: Localized | MISSING = MISSING
    iconID: int | MISSING = MISSING
    intelligence: int
    memory: int
    name: Localized
    perception: int
    raceID: int
    willpower: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_Activity:
    """Generated schema object."""

    materials: list[blueprints_Material] | MISSING = MISSING
    skills: list[blueprints_Skill] | MISSING = MISSING
    time: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_BlueprintsActivities:
    """Generated schema object."""

    copying: blueprints_Activity | MISSING = MISSING
    invention: blueprints_InventionActivity | MISSING = MISSING
    manufacturing: blueprints_ProductionActivity | MISSING = MISSING
    reaction: blueprints_ProductionActivity | MISSING = MISSING
    research_material: blueprints_Activity | MISSING = MISSING
    research_time: blueprints_Activity | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_InventionActivity:
    """Generated schema object."""

    materials: list[blueprints_Material] | MISSING = MISSING
    products: list[blueprints_InventionProduct] | MISSING = MISSING
    skills: list[blueprints_Skill] | MISSING = MISSING
    time: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_InventionProduct:
    """Generated schema object."""

    probability: int | float | MISSING = MISSING
    quantity: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_Material:
    """Generated schema object."""

    quantity: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_Product:
    """Generated schema object."""

    quantity: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_ProductionActivity:
    """Generated schema object."""

    materials: list[blueprints_Material] | MISSING = MISSING
    products: list[blueprints_Product] | MISSING = MISSING
    skills: list[blueprints_Skill] | MISSING = MISSING
    time: int


@dataclass(frozen=True, slots=True, kw_only=True)
class blueprints_Skill:
    """Generated schema object."""

    level: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class BlueprintsRecord:
    """Generated schema object."""

    activities: blueprints_BlueprintsActivities
    blueprintTypeID: int
    maxProductionLimit: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CategoriesRecord:
    """Generated schema object."""

    categoryID: int
    iconID: int | MISSING = MISSING
    name: Localized
    published: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class certificates_CertificatesSkillTypes:
    """Generated schema object."""

    advanced: int
    basic: int
    elite: int
    improved: int
    standard: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CertificatesRecord:
    """Generated schema object."""

    certificateID: int
    description: Localized
    groupID: int
    name: Localized
    recommendedFor: list[int] | MISSING = MISSING
    skillTypes: list[certificates_CertificatesSkillTypes]


@dataclass(frozen=True, slots=True, kw_only=True)
class ChangesRecord:
    """Generated schema object."""

    comparedWith: str
    tables: list[_changes_Table]


@dataclass(frozen=True, slots=True, kw_only=True)
class CharacterAttributesRecord:
    """Generated schema object."""

    attributeID: int
    description: str
    iconID: int
    name: Localized
    notes: str
    shortDescription: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CharacterTitlesRecord:
    """Generated schema object."""

    name: Localized
    titleID: str


@dataclass(frozen=True, slots=True, kw_only=True)
class cloneGrades_CloneGradesSkills:
    """Generated schema object."""

    level: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CloneGradesRecord:
    """Generated schema object."""

    cloneGradeID: int
    name: str
    skills: list[cloneGrades_CloneGradesSkills]


@dataclass(frozen=True, slots=True, kw_only=True)
class CompressibleTypesRecord:
    """Generated schema object."""

    compressedTypeID: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class contrabandTypes_ContrabandTypesFactions:
    """Generated schema object."""

    attackMinSec: int | float
    confiscateMinSec: int | float
    factionID: int
    fineByValue: int | float
    standingLoss: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class ContrabandTypesRecord:
    """Generated schema object."""

    factions: list[contrabandTypes_ContrabandTypesFactions]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class controlTowerResources_ControlTowerResourcesResources:
    """Generated schema object."""

    factionID: int | MISSING = MISSING
    minSecurityLevel: int | float | MISSING = MISSING
    purpose: int
    quantity: int
    resourceTypeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ControlTowerResourcesRecord:
    """Generated schema object."""

    resources: list[controlTowerResources_ControlTowerResourcesResources]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CorporationActivitiesRecord:
    """Generated schema object."""

    activityID: int
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class CorporationRoleGroupsRecord:
    """Generated schema object."""

    appliesTo: str
    appliesToGrantable: str
    isDivisional: bool
    isLocational: bool
    name: Localized
    roleGroupID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class CorporationRolesRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    name: Localized
    roleGroupIDs: list[int]
    roleID: int
    shortName: str


@dataclass(frozen=True, slots=True, kw_only=True)
class dbuffCollections_DbuffCollectionsItemModifiers:
    """Generated schema object."""

    dogmaAttributeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class dbuffCollections_DbuffCollectionsLocationGroupModifiers:
    """Generated schema object."""

    dogmaAttributeID: int
    groupID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class dbuffCollections_DbuffCollectionsLocationModifiers:
    """Generated schema object."""

    dogmaAttributeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class dbuffCollections_DbuffCollectionsLocationRequiredSkillModifiers:
    """Generated schema object."""

    dogmaAttributeID: int
    skillID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DbuffCollectionsRecord:
    """Generated schema object."""

    aggregateMode: str
    dbuffCollectionID: int
    developerDescription: str
    displayName: Localized | MISSING = MISSING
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


@dataclass(frozen=True, slots=True, kw_only=True)
class DogmaAttributeCategoriesRecord:
    """Generated schema object."""

    categoryID: int
    description: str | MISSING = MISSING
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class DogmaAttributesRecord:
    """Generated schema object."""

    attributeCategoryID: int | MISSING = MISSING
    attributeID: int
    chargeRechargeTimeID: int | MISSING = MISSING
    dataType: dogmaAttributes_DataType
    defaultValue: int | float
    description: str | MISSING = MISSING
    displayName: Localized | MISSING = MISSING
    displayWhenZero: bool | MISSING = MISSING
    highIsGood: bool
    iconID: int | MISSING = MISSING
    maxAttributeID: int | MISSING = MISSING
    minAttributeID: int | MISSING = MISSING
    name: str
    published: bool
    stackable: bool
    tooltipDescription: Localized | MISSING = MISSING
    tooltipTitle: Localized | MISSING = MISSING
    unitID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class dogmaEffects_DogmaEffectsModifierInfo:
    """Generated schema object."""

    domain: dogmaEffects_DogmaEffectsModifierInfo_Domain
    effectID: int | MISSING = MISSING
    func: dogmaEffects_DogmaEffectsModifierInfo_Func
    groupID: int | MISSING = MISSING
    modifiedAttributeID: int | MISSING = MISSING
    modifyingAttributeID: int | MISSING = MISSING
    operation: dogmaEffects_DogmaEffectsModifierInfo_Operation | MISSING = MISSING
    skillTypeID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class DogmaEffectsRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    disallowAutoRepeat: bool
    dischargeAttributeID: int | MISSING = MISSING
    displayName: Localized | MISSING = MISSING
    distribution: dogmaEffects_Distribution | MISSING = MISSING
    durationAttributeID: int | MISSING = MISSING
    effectCategoryID: dogmaEffects_EffectCategoryID
    effectID: int
    electronicChance: bool
    falloffAttributeID: int | MISSING = MISSING
    fittingUsageChanceAttributeID: int | MISSING = MISSING
    guid: str | MISSING = MISSING
    iconID: int | MISSING = MISSING
    isAssistance: bool
    isOffensive: bool
    isWarpSafe: bool
    modifierInfo: list[dogmaEffects_DogmaEffectsModifierInfo] | MISSING = MISSING
    name: str
    npcActivationChanceAttributeID: int | MISSING = MISSING
    npcUsageChanceAttributeID: int | MISSING = MISSING
    propulsionChance: bool
    published: bool
    rangeAttributeID: int | MISSING = MISSING
    rangeChance: bool
    resistanceAttributeID: int | MISSING = MISSING
    trackingSpeedAttributeID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class DogmaUnitsRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    displayName: Localized | MISSING = MISSING
    name: str
    unitID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DungeonsRecord:
    """Generated schema object."""

    allowedShipsList: list[int]
    archetypeID: int
    description: Localized | MISSING = MISSING
    dungeonID: int
    factionID: int | MISSING = MISSING
    gameplayDescription: Localized | MISSING = MISSING
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class dynamicItemAttributes_DynamicItemAttributesAttributeIDs:
    """Generated schema object."""

    attributeID: int
    highIsGood: bool | MISSING = MISSING
    max: int | float
    min: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class dynamicItemAttributes_DynamicItemAttributesInputOutputMapping:
    """Generated schema object."""

    applicableTypes: list[int]
    resultingType: int


@dataclass(frozen=True, slots=True, kw_only=True)
class DynamicItemAttributesRecord:
    """Generated schema object."""

    attributeIDs: list[dynamicItemAttributes_DynamicItemAttributesAttributeIDs]
    inputOutputMapping: list[
        dynamicItemAttributes_DynamicItemAttributesInputOutputMapping
    ]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class epicArcs_EpicArcsMissions:
    """Generated schema object."""

    agentID: int
    failMissionID: int | MISSING = MISSING
    missionID: int
    nextMissions: list[int] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class EpicArcsRecord:
    """Generated schema object."""

    arcRestartInterval: int
    epicArcID: int
    factionID: int | MISSING = MISSING
    iconID: int | MISSING = MISSING
    missions: list[epicArcs_EpicArcsMissions]
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class expertSystems_ExpertSystemsSkillsGranted:
    """Generated schema object."""

    level: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ExpertSystemsRecord:
    """Generated schema object."""

    associatedShipTypes: list[int] | MISSING = MISSING
    durationDays: int
    hidden: bool
    internalName: str
    retired: bool
    skillsGranted: list[expertSystems_ExpertSystemsSkillsGranted]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class FactionsRecord:
    """Generated schema object."""

    corporationID: int | MISSING = MISSING
    description: Localized | MISSING = MISSING
    factionID: int
    flatLogo: str | MISSING = MISSING
    flatLogoWithName: str | MISSING = MISSING
    iconID: int
    memberRaces: list[int]
    militiaCorporationID: int | MISSING = MISSING
    name: Localized
    shortDescription: Localized | MISSING = MISSING
    sizeFactor: int | float
    solarSystemID: int
    uniqueName: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot0:
    """Generated schema object."""

    abilityID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot1:
    """Generated schema object."""

    abilityID: int
    cooldownSeconds: int


@dataclass(frozen=True, slots=True, kw_only=True)
class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2:
    """Generated schema object."""

    abilityID: int
    charges: (
        fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2Charges | MISSING
    ) = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2Charges:
    """Generated schema object."""

    chargeCount: int
    rearmTimeSeconds: int


@dataclass(frozen=True, slots=True, kw_only=True)
class FighterAbilitiesByTypeRecord:
    """Generated schema object."""

    abilitySlot0: fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot0
    abilitySlot1: fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot1
    abilitySlot2: (
        fighterAbilitiesByType_FighterAbilitiesByTypeAbilitySlot2 | MISSING
    ) = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class FighterAbilitiesRecord:
    """Generated schema object."""

    disallowInHighSec: bool
    disallowInLowSec: bool
    displayName: Localized
    fighterAbilityID: int
    iconID: int
    targetMode: str
    tooltipText: Localized | MISSING = MISSING
    turretGraphicID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Boolean:
    """Generated schema object."""

    choiceLabel: Localized
    default: bool
    description: Localized
    iconID: str
    optionFalse: freelanceJobSchemas_Option
    optionTrue: freelanceJobSchemas_Option
    title: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_DeliveryLocation:
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    maxEntries: int
    title: Localized
    unsetDescription: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_InventoryType:
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    title: Localized
    unsetDescription: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_ItemDelivery:
    """Generated schema object."""

    deliveryLocation: freelanceJobSchemas_DeliveryLocation
    description: Localized
    iconID: str
    inventoryType: freelanceJobSchemas_InventoryType
    title: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Limit:
    """Generated schema object."""

    description: Localized
    iconID: str
    title: Localized
    unsetDescription: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Matcher:
    """Generated schema object."""

    acceptedValueTypes: list[str]
    description: Localized
    iconID: str
    maxEntries: int
    optional: bool
    title: Localized
    type: str
    unsetDescription: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Multiplier:
    """Generated schema object."""

    defaultValue: int | float | MISSING = MISSING
    description: Localized
    iconID: str
    maxValue: int | float
    minValue: int | float
    title: Localized
    unsetDescription: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Option:
    """Generated schema object."""

    description: Localized
    title: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Parameter:
    """Generated schema object."""

    boolean: freelanceJobSchemas_Boolean | MISSING = MISSING
    itemDelivery: freelanceJobSchemas_ItemDelivery | MISSING = MISSING
    key: str
    matcher: freelanceJobSchemas_Matcher | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class freelanceJobSchemas_Schema:
    """Generated schema object."""

    contentTags: list[str]
    contributionMultiplier: freelanceJobSchemas_Multiplier | MISSING = MISSING
    description: Localized
    iconID: str
    maxContributionsPerParticipant: freelanceJobSchemas_Limit | MISSING = MISSING
    maxProgressPerContribution: freelanceJobSchemas_Limit | MISSING = MISSING
    name: str
    parameters: list[freelanceJobSchemas_Parameter]
    progressDescription: Localized
    rewardDescription: Localized
    targetDescription: Localized
    title: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class FreelanceJobSchemasRecord:
    """Generated schema object."""

    major: int
    schemas: list[freelanceJobSchemas_Schema]


@dataclass(frozen=True, slots=True, kw_only=True)
class graphicMaterialSets_Color:
    """Generated schema object."""

    a: int | float
    b: int | float
    g: int | float
    r: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class GraphicMaterialSetsRecord:
    """Generated schema object."""

    colorHull: graphicMaterialSets_Color | MISSING = MISSING
    colorPrimary: graphicMaterialSets_Color | MISSING = MISSING
    colorSecondary: graphicMaterialSets_Color | MISSING = MISSING
    colorWindow: graphicMaterialSets_Color | MISSING = MISSING
    custommaterial1: str | MISSING = MISSING
    custommaterial2: str | MISSING = MISSING
    description: str | MISSING = MISSING
    material1: str | MISSING = MISSING
    material2: str | MISSING = MISSING
    material3: str | MISSING = MISSING
    material4: str | MISSING = MISSING
    materialSetID: int
    resPathInsert: str | MISSING = MISSING
    sofFactionName: str | MISSING = MISSING
    sofPatternName: str | MISSING = MISSING
    sofRaceHint: str | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class GraphicsRecord:
    """Generated schema object."""

    graphicFile: str | MISSING = MISSING
    graphicID: int
    iconFolder: str | MISSING = MISSING
    sofFactionName: str | MISSING = MISSING
    sofHullName: str | MISSING = MISSING
    sofLayout: list[str] | MISSING = MISSING
    sofMaterialSetID: int | MISSING = MISSING
    sofRaceName: str | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class GroupsRecord:
    """Generated schema object."""

    anchorable: bool | MISSING = MISSING
    anchored: bool | MISSING = MISSING
    categoryID: int
    fittableNonSingleton: bool | MISSING = MISSING
    groupID: int
    iconID: int | MISSING = MISSING
    name: Localized
    published: bool | MISSING = MISSING
    useBasePrice: bool | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class IconsRecord:
    """Generated schema object."""

    iconFile: str | MISSING = MISSING
    iconID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class IndustryActivitiesRecord:
    """Generated schema object."""

    activityID: int
    description: str
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class industryAssemblyLines_IndustryAssemblyLinesDetailsPerCategory:
    """Generated schema object."""

    categoryID: int
    costMultiplier: int | float | MISSING = MISSING
    materialMultiplier: int | float
    timeMultiplier: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class industryAssemblyLines_IndustryAssemblyLinesDetailsPerGroup:
    """Generated schema object."""

    costMultiplier: int | float | MISSING = MISSING
    groupID: int
    materialMultiplier: int | float
    timeMultiplier: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class industryAssemblyLines_IndustryAssemblyLinesDetailsPerTypeList:
    """Generated schema object."""

    materialMultiplier: int | float
    timeMultiplier: int | float
    typeListID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class IndustryAssemblyLinesRecord:
    """Generated schema object."""

    activityID: int
    assemblyLineID: int
    baseCostMultiplier: int | float | MISSING = MISSING
    baseMaterialMultiplier: int | float
    baseTimeMultiplier: int | float
    description: str | MISSING = MISSING
    detailsPerCategory: list[
        industryAssemblyLines_IndustryAssemblyLinesDetailsPerCategory
    ]
    detailsPerGroup: list[industryAssemblyLines_IndustryAssemblyLinesDetailsPerGroup]
    detailsPerTypeList: (
        list[industryAssemblyLines_IndustryAssemblyLinesDetailsPerTypeList] | MISSING
    ) = MISSING
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class industryInstallationTypes_IndustryInstallationTypesAssemblyLines:
    """Generated schema object."""

    assemblyLineID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class IndustryInstallationTypesRecord:
    """Generated schema object."""

    assemblyLines: list[
        industryInstallationTypes_IndustryInstallationTypesAssemblyLines
    ]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class industryModifierSources_Activity:
    """Generated schema object."""

    cost: list[industryModifierSources_Modifier] | MISSING = MISSING
    time: list[industryModifierSources_Modifier] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class industryModifierSources_FilteredModifier:
    """Generated schema object."""

    dogmaAttributeID: int
    filterID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class industryModifierSources_ManufacturingActivity:
    """Generated schema object."""

    cost: list[industryModifierSources_Modifier] | MISSING = MISSING
    material: list[industryModifierSources_FilteredModifier] | MISSING = MISSING
    time: list[industryModifierSources_FilteredModifier] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class industryModifierSources_Modifier:
    """Generated schema object."""

    dogmaAttributeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class industryModifierSources_ReactionActivity:
    """Generated schema object."""

    material: list[industryModifierSources_FilteredModifier]
    time: list[industryModifierSources_FilteredModifier]


@dataclass(frozen=True, slots=True, kw_only=True)
class IndustryModifierSourcesRecord:
    """Generated schema object."""

    copying: industryModifierSources_Activity | MISSING = MISSING
    invention: industryModifierSources_Activity | MISSING = MISSING
    manufacturing: industryModifierSources_ManufacturingActivity | MISSING = MISSING
    reaction: industryModifierSources_ReactionActivity | MISSING = MISSING
    researchMaterial: industryModifierSources_Activity | MISSING = MISSING
    researchTime: industryModifierSources_Activity | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class IndustryTargetFiltersRecord:
    """Generated schema object."""

    categoryIDs: list[int]
    groupIDs: list[int]
    name: str
    targetFilterID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class landmarks_LandmarksPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class LandmarksRecord:
    """Generated schema object."""

    description: Localized
    iconID: int | MISSING = MISSING
    landmarkID: int
    locationID: int | MISSING = MISSING
    name: Localized
    position: landmarks_LandmarksPosition


@dataclass(frozen=True, slots=True, kw_only=True)
class linkWithShip_LinkWithShipDbuffs:
    """Generated schema object."""

    dbuffID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class LinkWithShipRecord:
    """Generated schema object."""

    applyPvpFlag: bool | MISSING = MISSING
    canRelink: bool | MISSING = MISSING
    characterEnergyCost: int | float | MISSING = MISSING
    dbuffPostLinkDuration: int | MISSING = MISSING
    dbuffs: list[linkWithShip_LinkWithShipDbuffs] | MISSING = MISSING
    generateCynoInhibitor: bool | MISSING = MISSING
    keepDbuffDurationOnLinkBreak: bool | MISSING = MISSING
    linkDuration: int | MISSING = MISSING
    linkEffectGraphicIDOverride: int | MISSING = MISSING
    linkableShipTypeListID: int | MISSING = MISSING
    maxLinkRange: int | MISSING = MISSING
    omegaOnly: bool | MISSING = MISSING
    solarsystemInterferenceCost: int | float | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapAsteroidBelts_MapAsteroidBeltsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class mapAsteroidBelts_MapAsteroidBeltsStatistics:
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: int | float | MISSING = MISSING
    orbitPeriod: int | float
    orbitRadius: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: int | float
    temperature: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapAsteroidBeltsRecord:
    """Generated schema object."""

    asteroidBeltID: int
    celestialIndex: int
    orbitID: int
    orbitIndex: int
    position: mapAsteroidBelts_MapAsteroidBeltsPosition
    radius: int | float | MISSING = MISSING
    solarSystemID: int
    statistics: mapAsteroidBelts_MapAsteroidBeltsStatistics | MISSING = MISSING
    typeID: int
    uniqueName: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapConstellations_MapConstellationsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapConstellationsRecord:
    """Generated schema object."""

    constellationID: int
    factionID: int | MISSING = MISSING
    name: Localized
    position: mapConstellations_MapConstellationsPosition
    regionID: int
    solarSystemIDs: list[int]
    wormholeClassID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapMoons_MapMoonsAttributes:
    """Generated schema object."""

    heightMap1: int
    heightMap2: int
    shaderPreset: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapMoons_MapMoonsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class mapMoons_MapMoonsStatistics:
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: int | float | MISSING = MISSING
    orbitPeriod: int | float
    orbitRadius: int | float
    pressure: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: int | float
    temperature: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapMoonsRecord:
    """Generated schema object."""

    attributes: mapMoons_MapMoonsAttributes
    celestialIndex: int
    moonID: int
    npcStationIDs: list[int] | MISSING = MISSING
    orbitID: int
    orbitIndex: int
    position: mapMoons_MapMoonsPosition
    radius: int | float
    solarSystemID: int
    statistics: mapMoons_MapMoonsStatistics | MISSING = MISSING
    typeID: int
    uniqueName: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapPlanets_MapPlanetsAttributes:
    """Generated schema object."""

    heightMap1: int
    heightMap2: int
    population: bool
    shaderPreset: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapPlanets_MapPlanetsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class mapPlanets_MapPlanetsStatistics:
    """Generated schema object."""

    density: int | float
    eccentricity: int | float
    escapeVelocity: int | float
    locked: bool
    massDust: int | float
    massGas: int | float | MISSING = MISSING
    orbitPeriod: int | float | MISSING = MISSING
    orbitRadius: int | float | MISSING = MISSING
    pressure: int | float
    rotationRate: int | float
    spectralClass: str
    surfaceGravity: int | float | MISSING = MISSING
    temperature: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapPlanetsRecord:
    """Generated schema object."""

    asteroidBeltIDs: list[int] | MISSING = MISSING
    attributes: mapPlanets_MapPlanetsAttributes
    celestialIndex: int
    moonIDs: list[int] | MISSING = MISSING
    npcStationIDs: list[int] | MISSING = MISSING
    orbitID: int
    planetID: int
    position: mapPlanets_MapPlanetsPosition
    radius: int
    solarSystemID: int
    statistics: mapPlanets_MapPlanetsStatistics
    typeID: int
    uniqueName: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapRegions_MapRegionsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapRegionsRecord:
    """Generated schema object."""

    constellationIDs: list[int]
    description: Localized | MISSING = MISSING
    factionID: int | MISSING = MISSING
    name: Localized
    nebulaID: int
    position: mapRegions_MapRegionsPosition
    regionID: int
    wormholeClassID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapSecondarySuns_MapSecondarySunsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapSecondarySunsRecord:
    """Generated schema object."""

    effectBeaconTypeID: int
    position: mapSecondarySuns_MapSecondarySunsPosition
    solarSystemID: int
    sunID: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapSolarSystems_MapSolarSystemsPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class mapSolarSystems_MapSolarSystemsPosition2D:
    """Generated schema object."""

    x: int | float
    y: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapSolarSystemsRecord:
    """Generated schema object."""

    border: bool | MISSING = MISSING
    constellationID: int
    corridor: bool | MISSING = MISSING
    disallowedAnchorCategories: list[int] | MISSING = MISSING
    disallowedAnchorGroups: list[int] | MISSING = MISSING
    factionID: int | MISSING = MISSING
    fringe: bool | MISSING = MISSING
    hub: bool | MISSING = MISSING
    international: bool | MISSING = MISSING
    luminosity: int | float | MISSING = MISSING
    name: Localized
    planetIDs: list[int]
    position: mapSolarSystems_MapSolarSystemsPosition
    position2D: mapSolarSystems_MapSolarSystemsPosition2D | MISSING = MISSING
    radius: int | float
    regionID: int
    regional: bool | MISSING = MISSING
    securityClass: str | MISSING = MISSING
    securityStatus: int | float
    solarSystemID: int
    starID: int | MISSING = MISSING
    stargateIDs: list[int]
    visualEffect: str | MISSING = MISSING
    wormholeClassID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class mapStargates_MapStargatesDestination:
    """Generated schema object."""

    solarSystemID: int
    stargateID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapStargates_MapStargatesPosition:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapStargatesRecord:
    """Generated schema object."""

    destination: mapStargates_MapStargatesDestination
    position: mapStargates_MapStargatesPosition
    solarSystemID: int
    stargateID: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class mapStars_MapStarsStatistics:
    """Generated schema object."""

    age: int | float
    life: int | float
    luminosity: int | float
    spectralClass: str
    temperature: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MapStarsRecord:
    """Generated schema object."""

    radius: int
    solarSystemID: int
    starID: int
    statistics: mapStars_MapStarsStatistics | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MarketGroupsRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    hasTypes: bool
    iconID: int | MISSING = MISSING
    marketGroupID: int
    name: Localized
    parentGroupID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class masteries_MasteriesLevels:
    """Generated schema object."""

    certificateIDs: list[int]
    level: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MasteriesRecord:
    """Generated schema object."""

    levels: list[masteries_MasteriesLevels]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MercenaryTacticalOperationsRecord:
    """Generated schema object."""

    anarchyImpact: int
    description: Localized
    developmentImpact: int
    dungeonID: int
    infomorphBonus: int
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class metaGroups_MetaGroupsColor:
    """Generated schema object."""

    b: int | float
    g: int | float
    r: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class MetaGroupsRecord:
    """Generated schema object."""

    color: metaGroups_MetaGroupsColor | MISSING = MISSING
    description: Localized | MISSING = MISSING
    iconID: int | MISSING = MISSING
    iconSuffix: str | MISSING = MISSING
    metaGroupID: int
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class MetenoxMoonDrillRecord:
    """Generated schema object."""

    miningCycleTime: int | MISSING = MISSING
    miningEfficiency: int | float | MISSING = MISSING
    reagentsConsumedPerCycle: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Annotations:
    """Generated schema object."""

    requiredEnlistmentWithFactionID: int | MISSING = MISSING
    restrictionTooltip: Localized | MISSING = MISSING
    warning1: Localized | MISSING = MISSING
    warning2: Localized | MISSING = MISSING
    warning3: Localized | MISSING = MISSING
    warning4: Localized | MISSING = MISSING
    warning5: Localized | MISSING = MISSING
    warning6: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Configuration:
    """Generated schema object."""

    name: str
    parameters: list[militaryCampaignObjectives_Parameter]


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Matcher:
    """Generated schema object."""

    values: list[militaryCampaignObjectives_MatcherValues]


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_MatcherValues:
    """Generated schema object."""

    valueType: str
    values: list[str] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Parameter:
    """Generated schema object."""

    key: str
    matcher: militaryCampaignObjectives_Matcher | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Reward:
    """Generated schema object."""

    amountPerInterval: int
    issuer: Issuer
    progressInterval: int


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Rewards:
    """Generated schema object."""

    isk: militaryCampaignObjectives_Reward | MISSING = MISSING
    lp: militaryCampaignObjectives_Reward | MISSING = MISSING
    standing: militaryCampaignObjectives_Standing | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaignObjectives_Standing:
    """Generated schema object."""

    gainPercentPerInterval: int | float
    issuer: Issuer
    progressInterval: int


@dataclass(frozen=True, slots=True, kw_only=True)
class MilitaryCampaignObjectivesRecord:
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


@dataclass(frozen=True, slots=True, kw_only=True)
class militaryCampaigns_Annotations:
    """Generated schema object."""

    achievementUUID: str | MISSING = MISSING
    aoCampaignCardButtonImage: str | MISSING = MISSING
    backgroundVideoLoop: str | MISSING = MISSING
    briefingBackground: str | MISSING = MISSING
    briefingFailureDescription: Localized | MISSING = MISSING
    briefingFailureHeader: Localized | MISSING = MISSING
    briefingFinalWords: Localized | MISSING = MISSING
    briefingForeground: str | MISSING = MISSING
    briefingGoalDescription: Localized | MISSING = MISSING
    briefingHeader: Localized | MISSING = MISSING
    briefingMiddleground: str | MISSING = MISSING
    briefingSuccessDescription: Localized | MISSING = MISSING
    briefingSuccessHeader: Localized | MISSING = MISSING
    campaignSet: str | MISSING = MISSING
    dashboardAmbientBackground: str | MISSING = MISSING
    dashboardBackground: str | MISSING = MISSING
    dashboardForeground: str | MISSING = MISSING
    dashboardMiddleground: str | MISSING = MISSING
    finishedCampaignEnded: Localized | MISSING = MISSING
    finishedFailureDescription: Localized | MISSING = MISSING
    finishedResolutionStateFailure: Localized | MISSING = MISSING
    finishedResolutionStateSuccess: Localized | MISSING = MISSING
    finishedSuccessDescription: Localized | MISSING = MISSING
    foregroundVideoIntro: str | MISSING = MISSING
    foregroundVideoLoop: str | MISSING = MISSING
    foregroundVideoOutro: str | MISSING = MISSING
    infoLabel: Localized | MISSING = MISSING
    infoLabelHint: Localized | MISSING = MISSING
    mapFocusEntityID: int | MISSING = MISSING
    mapHeader: Localized | MISSING = MISSING
    mapSection1Paragraph: Localized | MISSING = MISSING
    mapSection1Title: Localized | MISSING = MISSING
    mapSection2Paragraph: Localized | MISSING = MISSING
    mapSection2Title: Localized | MISSING = MISSING
    mapSection3Paragraph: Localized | MISSING = MISSING
    mapSection3Title: Localized | MISSING = MISSING
    mapSubheader: Localized | MISSING = MISSING
    mapTitle: Localized | MISSING = MISSING
    middlegroundVideoIntro: str | MISSING = MISSING
    middlegroundVideoLoop: str | MISSING = MISSING
    middlegroundVideoOutro: str | MISSING = MISSING
    presentingCharacterName: Localized | MISSING = MISSING
    presentingCharacterSubtitle: Localized | MISSING = MISSING
    presentingCharacterTexturePath: str | MISSING = MISSING
    race: str | MISSING = MISSING
    themePack: str | MISSING = MISSING
    towCampaignCardButtonImage: str | MISSING = MISSING
    uiIndex: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class MilitaryCampaignsRecord:
    """Generated schema object."""

    annotations: militaryCampaigns_Annotations
    campaignID: str
    issuer: Issuer
    subtitle: Localized
    targetProgress: int
    title: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsCourierMission:
    """Generated schema object."""

    objectiveQuantity: int | MISSING = MISSING
    objectiveSingleton: bool | MISSING = MISSING
    objectiveTypeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsExtraStandings:
    """Generated schema object."""

    factionID: int
    standing: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsKillMission:
    """Generated schema object."""

    dropItemInMissionContainer: int | MISSING = MISSING
    dungeonID: int | MISSING = MISSING
    objectiveQuantity: int | MISSING = MISSING
    objectiveTypeID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsMessages:
    """Generated schema object."""

    kind: missions_MissionsMessages_Kind
    text: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsMissionRewards:
    """Generated schema object."""

    bonusReward: missions_MissionsMissionRewardsBonusReward | MISSING = MISSING
    bonusTimeInterval: int | MISSING = MISSING
    reward: missions_MissionsMissionRewardsReward | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsMissionRewardsBonusReward:
    """Generated schema object."""

    rewardQuantity: int | MISSING = MISSING
    rewardTypeID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class missions_MissionsMissionRewardsReward:
    """Generated schema object."""

    rewardQuantity: int | MISSING = MISSING
    rewardTypeID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class MissionsRecord:
    """Generated schema object."""

    agentTypeID: int | MISSING = MISSING
    corporationID: int | MISSING = MISSING
    courierMission: missions_MissionsCourierMission | MISSING = MISSING
    expirationTime: int | MISSING = MISSING
    extraStandings: list[missions_MissionsExtraStandings] | MISSING = MISSING
    factionID: int | MISSING = MISSING
    hasStandingRewards: bool | MISSING = MISSING
    initialAgentGiftQuantity: int | MISSING = MISSING
    initialAgentGiftTypeID: int | MISSING = MISSING
    killMission: missions_MissionsKillMission | MISSING = MISSING
    messages: list[missions_MissionsMessages] | MISSING = MISSING
    missionID: int
    missionRewards: missions_MissionsMissionRewards | MISSING = MISSING
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class NotificationTypesRecord:
    """Generated schema object."""

    displayName: Localized | MISSING = MISSING
    internalName: str
    notificationTypeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCharacters_NpcCharactersAgent:
    """Generated schema object."""

    agentTypeID: int
    divisionID: int
    isLocator: bool
    level: int


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCharacters_NpcCharactersSkills:
    """Generated schema object."""

    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class NpcCharactersRecord:
    """Generated schema object."""

    agent: npcCharacters_NpcCharactersAgent | MISSING = MISSING
    ancestryID: int | MISSING = MISSING
    bloodlineID: int
    careerID: int | MISSING = MISSING
    ceo: bool
    characterID: int
    corporationID: int
    description: str | MISSING = MISSING
    gender: bool
    locationID: int | MISSING = MISSING
    name: Localized
    raceID: int
    schoolID: int | MISSING = MISSING
    skills: list[npcCharacters_NpcCharactersSkills] | MISSING = MISSING
    specialityID: int | MISSING = MISSING
    startDate: str | MISSING = MISSING
    uniqueName: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class NpcCorporationDivisionsRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    displayName: str | MISSING = MISSING
    divisionID: int
    internalName: str
    leaderTypeName: Localized
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCorporations_NpcCorporationsCorporationTrades:
    """Generated schema object."""

    typeID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCorporations_NpcCorporationsDivisions:
    """Generated schema object."""

    divisionID: int
    divisionNumber: int
    leaderID: int
    size: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCorporations_NpcCorporationsExchangeRates:
    """Generated schema object."""

    corporationID: int
    rate: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class npcCorporations_NpcCorporationsInvestors:
    """Generated schema object."""

    corporationID: int
    shares: int


@dataclass(frozen=True, slots=True, kw_only=True)
class NpcCorporationsRecord:
    """Generated schema object."""

    allowedMemberRaces: list[int] | MISSING = MISSING
    ceoID: int | MISSING = MISSING
    corporationID: int
    corporationTrades: (
        list[npcCorporations_NpcCorporationsCorporationTrades] | MISSING
    ) = MISSING
    deleted: bool
    description: Localized | MISSING = MISSING
    divisions: list[npcCorporations_NpcCorporationsDivisions] | MISSING = MISSING
    enemyID: int | MISSING = MISSING
    exchangeRates: list[npcCorporations_NpcCorporationsExchangeRates] | MISSING = (
        MISSING
    )
    extent: npcCorporations_Extent
    factionID: int | MISSING = MISSING
    friendID: int | MISSING = MISSING
    hasPlayerPersonnelManager: bool
    iconID: int | MISSING = MISSING
    initialPrice: int
    investors: list[npcCorporations_NpcCorporationsInvestors] | MISSING = MISSING
    lpOfferTables: list[int] | MISSING = MISSING
    mainActivityID: int | MISSING = MISSING
    memberLimit: int
    minSecurity: int | float
    minimumJoinStanding: int
    name: Localized
    raceID: int | MISSING = MISSING
    secondaryActivityID: int | MISSING = MISSING
    sendCharTerminationMessage: bool
    shares: int
    size: npcCorporations_Size
    sizeFactor: int | float | MISSING = MISSING
    solarSystemID: int | MISSING = MISSING
    stationID: int | MISSING = MISSING
    taxRate: int | float
    tickerName: str
    uniqueName: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class npcStations_Position:
    """Generated schema object."""

    x: int | float
    y: int | float
    z: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class NpcStationsRecord:
    """Generated schema object."""

    celestialIndex: int | MISSING = MISSING
    operationID: int
    orbitID: int
    orbitIndex: int | MISSING = MISSING
    ownerID: int
    position: npcStations_Position
    reprocessingEfficiency: int | float
    reprocessingHangarFlag: int
    reprocessingStationsTake: int | float
    solarSystemID: int
    stationID: int
    typeID: int
    useOperationName: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class planetResources_Reagent:
    """Generated schema object."""

    amount_per_cycle: int
    cycle_period: int
    secured_capacity: int
    type_id: int
    unsecured_capacity: int


@dataclass(frozen=True, slots=True, kw_only=True)
class PlanetResourcesRecord:
    """Generated schema object."""

    celestialID: int
    power: int
    reagent: planetResources_Reagent | MISSING = MISSING
    workforce: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class planetSchematics_PlanetSchematicsTypes:
    """Generated schema object."""

    isInput: bool
    quantity: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class PlanetSchematicsRecord:
    """Generated schema object."""

    cycleTime: int
    name: Localized
    pins: list[int]
    schematicID: int
    types: list[planetSchematics_PlanetSchematicsTypes]


@dataclass(frozen=True, slots=True, kw_only=True)
class proximityTrap_ProximityTrapDbuffs:
    """Generated schema object."""

    dbuffID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class ProximityTrapRecord:
    """Generated schema object."""

    dbuffDuration: int | MISSING = MISSING
    dbuffs: list[proximityTrap_ProximityTrapDbuffs] | MISSING = MISSING
    forceDecloakDuration: int | MISSING = MISSING
    resetDelay: int | MISSING = MISSING
    showPerimeterLights: bool | MISSING = MISSING
    triggerDelay: int | MISSING = MISSING
    triggerFilterTypeListID: int | MISSING = MISSING
    triggerRange: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class races_RacesSkills:
    """Generated schema object."""

    level: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class RacesRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    iconID: int | MISSING = MISSING
    name: Localized
    raceID: int
    shipTypeID: int | MISSING = MISSING
    skills: list[races_RacesSkills] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class SchemaChangelogRecord:
    """Generated schema object."""

    afterBuildNumber: int
    date: str
    tables: list[_schemaChangelog_ChangedTable]


@dataclass(frozen=True, slots=True, kw_only=True)
class SchoolMapRecord:
    """Generated schema object."""

    schoolID: int
    schoolMapID: int
    solarSystemID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SchoolsRecord:
    """Generated schema object."""

    careerAgents: list[int] | MISSING = MISSING
    careerID: int
    characterDescription: Localized | MISSING = MISSING
    corporationID: int
    description: Localized | MISSING = MISSING
    iconID: int | MISSING = MISSING
    isStarterSpaceSchool: bool | MISSING = MISSING
    name: Localized
    raceID: int
    schoolID: int
    startingStations: list[int] | MISSING = MISSING
    title: Localized | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class SdeRecord:
    """Generated schema object."""

    buildNumber: int
    key: str
    releaseDate: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ShipTreeElementsRecord:
    """Generated schema object."""

    description: Localized
    elementID: int
    icon: str
    name: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class shipTreeFactions_ShipTreeFactionsElements:
    """Generated schema object."""

    elementID: int
    position: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShipTreeFactionsRecord:
    """Generated schema object."""

    description: Localized
    elements: list[shipTreeFactions_ShipTreeFactionsElements]
    factionID: int
    icon: str


@dataclass(frozen=True, slots=True, kw_only=True)
class shipTreeGroups_ShipTreeGroupsElements:
    """Generated schema object."""

    elementID: int
    position: int


@dataclass(frozen=True, slots=True, kw_only=True)
class shipTreeGroups_ShipTreeGroupsPreReqSkills:
    """Generated schema object."""

    factionID: int
    skills: list[shipTreeGroups_ShipTreeGroupsPreReqSkillsSkills]


@dataclass(frozen=True, slots=True, kw_only=True)
class shipTreeGroups_ShipTreeGroupsPreReqSkillsSkills:
    """Generated schema object."""

    display: bool
    level: int
    skillTypeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ShipTreeGroupsRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    elements: list[shipTreeGroups_ShipTreeGroupsElements]
    groupID: int
    icon: str
    iconLarge: str
    iconSmall: str
    iconSmallNPC: str
    name: Localized
    preReqSkills: list[shipTreeGroups_ShipTreeGroupsPreReqSkills]


@dataclass(frozen=True, slots=True, kw_only=True)
class skillPlans_SkillPlansMilestones:
    """Generated schema object."""

    level: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class skillPlans_SkillPlansSkillRequirements:
    """Generated schema object."""

    level: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkillPlansRecord:
    """Generated schema object."""

    careerPathID: int | MISSING = MISSING
    description: Localized | MISSING = MISSING
    factionID: int | MISSING = MISSING
    internalName: str | MISSING = MISSING
    milestones: list[skillPlans_SkillPlansMilestones] | MISSING = MISSING
    name: Localized | MISSING = MISSING
    npcCorporationDivision: int | MISSING = MISSING
    skillPlanID: int
    skillRequirements: list[skillPlans_SkillPlansSkillRequirements]


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinLicensesRecord:
    """Generated schema object."""

    duration: int
    isSingleUse: bool | MISSING = MISSING
    licenseTypeID: int
    skinID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinMaterialsRecord:
    """Generated schema object."""

    displayName: Localized | MISSING = MISSING
    materialSetID: int
    skinMaterialID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrComponentCategoriesRecord:
    """Generated schema object."""

    categoryID: int
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class skinrComponentPointValues_SkinrComponentPointValuesRarities:
    """Generated schema object."""

    points: int
    rarityID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrComponentPointValuesRecord:
    """Generated schema object."""

    categoryID: int
    rarities: list[skinrComponentPointValues_SkinrComponentPointValuesRarities]


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrComponentRaritiesRecord:
    """Generated schema object."""

    name: Localized
    rank: int
    rarityID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class skinrComponents_SkinrComponentsAssociatedTypeIDs:
    """Generated schema object."""

    licenseUsesGranted: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class skinrComponents_SkinrComponentsSequenceBinder:
    """Generated schema object."""

    count: int
    itemTypeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrComponentsRecord:
    """Generated schema object."""

    associatedTypeIds: list[skinrComponents_SkinrComponentsAssociatedTypeIDs]
    category: int
    componentID: int
    finish: skinrComponents_Finish
    iconFile: str
    name: Localized
    projectionTypeU: str
    projectionTypeV: str
    published: bool | MISSING = MISSING
    rarity: int
    resourceFile: str
    sequenceBinder: skinrComponents_SkinrComponentsSequenceBinder


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrSlotCategoriesRecord:
    """Generated schema object."""

    categoryID: int
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrSlotConfigurationsRecord:
    """Generated schema object."""

    allowAllShips: bool | MISSING = MISSING
    config: list[int]
    id: int
    name: str
    priority: int
    ships: list[int] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrSlotNamesRecord:
    """Generated schema object."""

    id: int
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrSlotsRecord:
    """Generated schema object."""

    allowedDesignComponentCategories: list[int]
    category: int
    name: Localized
    slotID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class skinrSlotsToMaterials_SkinrSlotsToMaterialsSlots:
    """Generated schema object."""

    materialID: int
    slotID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrSlotsToMaterialsRecord:
    """Generated schema object."""

    factionID: int
    slots: list[skinrSlotsToMaterials_SkinrSlotsToMaterialsSlots]


@dataclass(frozen=True, slots=True, kw_only=True)
class skinrTierThresholds_SkinrTierThresholdsTiers:
    """Generated schema object."""

    level: int
    maxPoints: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinrTierThresholdsRecord:
    """Generated schema object."""

    infoBubbleGroupID: int
    tiers: list[skinrTierThresholds_SkinrTierThresholdsTiers]


@dataclass(frozen=True, slots=True, kw_only=True)
class SkinsRecord:
    """Generated schema object."""

    allowCCPDevs: bool
    internalName: str
    isStructureSkin: bool | MISSING = MISSING
    skinID: int
    skinMaterialID: int
    types: list[int]
    visibleSerenity: bool
    visibleTranquility: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class sovereigntyUpgrades_SovereigntyUpgradesFuel:
    """Generated schema object."""

    hourly_upkeep: int
    startup_cost: int
    type_id: int


@dataclass(frozen=True, slots=True, kw_only=True)
class SovereigntyUpgradesRecord:
    """Generated schema object."""

    fuel: sovereigntyUpgrades_SovereigntyUpgradesFuel | MISSING = MISSING
    mutually_exclusive_group: str
    power_allocation: int
    power_production: int
    typeID: int
    workforce_allocation: int
    workforce_production: int


@dataclass(frozen=True, slots=True, kw_only=True)
class stationOperations_StationOperationsStationTypes:
    """Generated schema object."""

    raceID: int
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class StationOperationsRecord:
    """Generated schema object."""

    activityID: int
    border: int | float
    corridor: int | float
    description: Localized | MISSING = MISSING
    fringe: int | float
    hub: int | float
    manufacturingFactor: int | float
    operationID: int
    operationName: Localized
    ratio: int | float
    researchFactor: int | float
    services: list[int]
    stationTypes: list[stationOperations_StationOperationsStationTypes] | MISSING = (
        MISSING
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class StationServicesRecord:
    """Generated schema object."""

    description: Localized | MISSING = MISSING
    serviceID: int
    serviceName: Localized


@dataclass(frozen=True, slots=True, kw_only=True)
class stationStandingsRestrictions_StationStandingsRestrictionsServices:
    """Generated schema object."""

    serviceID: int
    standing: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class StationStandingsRestrictionsRecord:
    """Generated schema object."""

    id: int
    services: list[stationStandingsRestrictions_StationStandingsRestrictionsServices]


@dataclass(frozen=True, slots=True, kw_only=True)
class systemDbuffEmitters_SystemDbuffEmittersDbuffs:
    """Generated schema object."""

    dbuffCollectionID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class SystemDbuffEmittersRecord:
    """Generated schema object."""

    dbuffs: list[systemDbuffEmitters_SystemDbuffEmittersDbuffs] | MISSING = MISSING
    duration: int | MISSING = MISSING
    excludeProtected: bool | MISSING = MISSING
    interval: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class systemWideEffects_SystemWideEffectsDbuffs:
    """Generated schema object."""

    dbuffID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class SystemWideEffectsRecord:
    """Generated schema object."""

    dbuffs: list[systemWideEffects_SystemWideEffectsDbuffs] | MISSING = MISSING
    eligibleTypeListID: int | MISSING = MISSING
    environmentTypeID: int | MISSING = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TranslationLanguagesRecord:
    """Generated schema object."""

    language: str
    name: str


@dataclass(frozen=True, slots=True, kw_only=True)
class typeBonus_Bonus:
    """Generated schema object."""

    bonus: int | float | MISSING = MISSING
    bonusText: Localized
    importance: int
    unitID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class typeBonus_TypeBonusMiscBonuses:
    """Generated schema object."""

    bonus: int | float | MISSING = MISSING
    bonusText: Localized
    importance: int
    isPositive: bool | MISSING = MISSING
    unitID: int | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class typeBonus_TypeBonusTypes:
    """Generated schema object."""

    bonuses: list[typeBonus_Bonus]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeBonusRecord:
    """Generated schema object."""

    iconID: int | MISSING = MISSING
    miscBonuses: list[typeBonus_TypeBonusMiscBonuses] | MISSING = MISSING
    roleBonuses: list[typeBonus_Bonus] | MISSING = MISSING
    typeID: int
    types: list[typeBonus_TypeBonusTypes] | MISSING = MISSING


@dataclass(frozen=True, slots=True, kw_only=True)
class typeDogma_TypeDogmaDogmaAttributes:
    """Generated schema object."""

    attributeID: int
    value: int | float


@dataclass(frozen=True, slots=True, kw_only=True)
class typeDogma_TypeDogmaDogmaEffects:
    """Generated schema object."""

    effectID: int
    isDefault: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeDogmaRecord:
    """Generated schema object."""

    dogmaAttributes: list[typeDogma_TypeDogmaDogmaAttributes]
    dogmaEffects: list[typeDogma_TypeDogmaDogmaEffects]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class typeElements_TypeElementsElements:
    """Generated schema object."""

    elementID: int
    position: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeElementsRecord:
    """Generated schema object."""

    elements: list[typeElements_TypeElementsElements]
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeListsRecord:
    """Generated schema object."""

    displayDescription: Localized | MISSING = MISSING
    displayName: Localized | MISSING = MISSING
    excludedCategoryIDs: list[int]
    excludedGroupIDs: list[int]
    excludedTypeIDs: list[int]
    includedCategoryIDs: list[int]
    includedGroupIDs: list[int]
    includedTypeIDs: list[int]
    name: str
    typeListID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class typeMaterials_TypeMaterialsMaterials:
    """Generated schema object."""

    materialTypeID: int
    quantity: int


@dataclass(frozen=True, slots=True, kw_only=True)
class typeMaterials_TypeMaterialsRandomizedMaterials:
    """Generated schema object."""

    materialTypeID: int
    quantityMax: int
    quantityMin: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeMaterialsRecord:
    """Generated schema object."""

    materials: list[typeMaterials_TypeMaterialsMaterials]
    randomizedMaterials: (
        list[typeMaterials_TypeMaterialsRandomizedMaterials] | MISSING
    ) = MISSING
    typeID: int


@dataclass(frozen=True, slots=True, kw_only=True)
class TypesRecord:
    """Generated schema object."""

    basePrice: int | float | MISSING = MISSING
    capacity: int | float | MISSING = MISSING
    description: Localized | MISSING = MISSING
    factionID: int | MISSING = MISSING
    graphicID: int | MISSING = MISSING
    groupID: int
    iconID: int | MISSING = MISSING
    isDynamicType: bool | MISSING = MISSING
    isRepackable: bool | MISSING = MISSING
    marketGroupID: int | MISSING = MISSING
    mass: int | float | MISSING = MISSING
    metaGroupID: int | MISSING = MISSING
    metaLevel: int | MISSING = MISSING
    name: Localized
    packagedVolume: int | float | MISSING = MISSING
    portionSize: int | MISSING = MISSING
    published: bool | MISSING = MISSING
    raceID: int | MISSING = MISSING
    radius: int | float | MISSING = MISSING
    shipTreeGroupID: int | MISSING = MISSING
    soundID: int | MISSING = MISSING
    techLevel: int | MISSING = MISSING
    typeID: int
    variationParentTypeID: int | MISSING = MISSING
    volume: int | float | MISSING = MISSING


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
